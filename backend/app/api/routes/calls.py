"""Call recordings and leads. Personal data: owner and admin only."""

import asyncio
from dataclasses import asdict
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.auth.rbac import get_current_user, require_roles
from app.core.config import Settings, get_settings
from app.integrations.sarvam.platform import (
    SarvamPlatformClient,
    SarvamPlatformError,
    missing_settings,
    normalise_phone,
)
from app.repositories.auth_repository import AdminAccount
from app.repositories.call_repository import CallRecord
from app.services.auth_service import AuthService, get_auth_service
from app.services.call_service import (
    AUDIO_TYPES,
    MAX_RECORDING_BYTES,
    CallError,
    CallNotFoundError,
    CallService,
    get_call_service,
)

router = APIRouter(
    prefix="/api/v1/calls",
    tags=["calls"],
    dependencies=[Depends(require_roles("owner", "admin"))],
)


class CallUpdate(BaseModel):
    lead_status: Optional[str] = None
    contact_name: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = Field(default=None, max_length=2000)


def _view(record: CallRecord) -> Dict[str, Any]:
    data = asdict(record)
    data["transcript"] = data.pop("transcript_json")
    data["has_recording"] = bool(data.pop("recording_file"))
    return data


def _http(exc: CallError) -> HTTPException:
    return HTTPException(status_code=404 if isinstance(exc, CallNotFoundError) else 400, detail=str(exc))


@router.get("")
async def list_calls(leads: bool = False, service: CallService = Depends(get_call_service)) -> Dict[str, Any]:
    return {"success": True, "calls": [_view(r) for r in service.list_calls(leads_only=leads)]}


@router.post("", status_code=201)
async def add_call(
    phone: str = Form(..., max_length=30),
    contact_name: str = Form(default="", max_length=100),
    direction: str = Form(default="outgoing", pattern="^(incoming|outgoing)$"),
    lead_status: str = Form(default=""),
    notes: str = Form(default="", max_length=2000),
    recording: Optional[UploadFile] = File(default=None),
    user: AdminAccount = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> Dict[str, Any]:
    filename, audio = "", b""
    if recording is not None and recording.filename:
        filename, audio = recording.filename, await recording.read(MAX_RECORDING_BYTES + 1)
    try:
        record = service.add_manual(
            phone, contact_name, direction, lead_status, notes, user.username, filename, audio
        )
    except CallError as exc:
        raise _http(exc) from exc
    return {"success": True, "call": _view(record)}


def get_platform_client(settings: Settings = Depends(get_settings)) -> SarvamPlatformClient:
    return SarvamPlatformClient(settings)


class DialRequest(BaseModel):
    phone: str = Field(max_length=30)
    contact_name: str = Field(default="", max_length=100)


@router.get("/setup")
async def setup_status(
    settings: Settings = Depends(get_settings), service: CallService = Depends(get_call_service)
) -> Dict[str, Any]:
    """What is still needed before calls can be placed or fetched (names only, no values)."""
    return {
        "success": True,
        "sync_missing": missing_settings(settings),
        "calling_missing": missing_settings(settings, for_calling=True),
        "last_sync_at": service.last_sync_at,
        "last_sync_error": service.last_sync_error,
    }


@router.post("/sync")
async def sync_calls(
    settings: Settings = Depends(get_settings),
    service: CallService = Depends(get_call_service),
    client: SarvamPlatformClient = Depends(get_platform_client),
) -> Dict[str, Any]:
    if missing := missing_settings(settings):
        raise HTTPException(status_code=409, detail=f"Not set up yet. Add to backend/.env: {', '.join(missing)}")
    try:
        counts = await asyncio.to_thread(service.sync_from_sarvam, client, settings.sarvam_sync_days)
    except SarvamPlatformError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"success": True, **counts}


@router.post("/dial", status_code=202)
async def dial(
    payload: DialRequest,
    user: AdminAccount = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    service: CallService = Depends(get_call_service),
    client: SarvamPlatformClient = Depends(get_platform_client),
    auth_service: AuthService = Depends(get_auth_service),
) -> Dict[str, Any]:
    """Ask Diya to call one number."""
    if missing := missing_settings(settings, for_calling=True):
        raise HTTPException(status_code=409, detail=f"Calling is not set up. Add to backend/.env: {', '.join(missing)}")
    try:
        phone = normalise_phone(payload.phone)
    except SarvamPlatformError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if service.do_not_call(phone):
        raise HTTPException(
            status_code=409,
            detail="This person is marked Not interested. Change their status before calling again.",
        )
    try:
        await asyncio.to_thread(client.add_to_campaign, phone, payload.contact_name.strip())
        outcome, error = "success", None
    except SarvamPlatformError as exc:
        outcome, error = "failure", exc
    auth_service.repository.write_audit_log(
        actor_username=user.username,
        action="CALL_REQUEST",
        resource=f"number ending {phone[-4:]}",
        status=outcome,
    )
    if error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return {"success": True, "message": "Diya will call this number shortly."}


@router.patch("/{call_id}")
async def update_call(
    call_id: str,
    payload: CallUpdate,
    user: AdminAccount = Depends(get_current_user),
    service: CallService = Depends(get_call_service),
) -> Dict[str, Any]:
    try:
        record = service.update(call_id, user.username, **payload.model_dump())
    except CallError as exc:
        raise _http(exc) from exc
    return {"success": True, "call": _view(record)}


@router.get("/{call_id}/recording")
async def get_recording(call_id: str, service: CallService = Depends(get_call_service)) -> FileResponse:
    try:
        path = service.recording_path(call_id)
    except CallError as exc:
        raise _http(exc) from exc
    return FileResponse(
        path,
        media_type=AUDIO_TYPES.get(path.suffix, "application/octet-stream"),
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{call_id}", dependencies=[Depends(require_roles("owner"))])
async def delete_call(call_id: str, service: CallService = Depends(get_call_service)) -> Dict[str, Any]:
    try:
        service.delete(call_id)
    except CallError as exc:
        raise _http(exc) from exc
    return {"success": True}
