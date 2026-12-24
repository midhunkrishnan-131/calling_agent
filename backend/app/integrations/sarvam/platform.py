"""Sarvam Voice Agents platform APIs: place calls, list calls, fetch recordings.

Documented at docs.sarvam.ai (cohort stream, analytics interactions and
recordings). Sarvam dials through the Vobiz account connected in its dashboard
and records every call itself.
"""

import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import httpx

from app.core.config import Settings, _is_missing_or_placeholder

_INTERACTION_ID = re.compile(r"^\d{8}/[A-Za-z0-9_\-]+$")
_PHONE = re.compile(r"^(\+[1-9]\d{7,14}|[6-9]\d{9})$")
MAX_DOWNLOAD_BYTES = 100 * 1024 * 1024
_PAGE = 200


class SarvamPlatformError(RuntimeError):
    """Messages carry no phone numbers, keys or response bodies."""


def missing_settings(settings: Settings, for_calling: bool = False) -> List[str]:
    """Names of the environment variables still needed."""
    needed = ["SARVAM_API_KEY", "SARVAM_ORG_ID", "SARVAM_WORKSPACE_ID", "SARVAM_APP_ID"]
    if for_calling:
        needed.append("SARVAM_CAMPAIGN_ID")
    missing = [n for n in needed if _is_missing_or_placeholder(getattr(settings, n.lower()))]
    if for_calling and not settings.sarvam_outbound_enabled:
        missing.append("SARVAM_OUTBOUND_ENABLED=true")
    return missing


def normalise_phone(phone: str) -> str:
    cleaned = re.sub(r"[\s\-()]", "", phone)
    if not _PHONE.match(cleaned):
        raise SarvamPlatformError("Enter a 10-digit Indian mobile number, or a number starting with + and the country code.")
    return cleaned if cleaned.startswith("+") else f"+91{cleaned}"


class SarvamPlatformClient:
    def __init__(self, settings: Settings, transport: Optional[httpx.BaseTransport] = None) -> None:
        self._settings = settings
        self._http = httpx.Client(
            base_url=settings.sarvam_apps_url.rstrip("/"),
            headers={"X-API-Key": settings.sarvam_api_key},
            timeout=30.0,
            transport=transport,
        )

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            response = self._http.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise SarvamPlatformError(f"Sarvam could not be reached ({type(exc).__name__}).") from None
        if not response.is_success:
            raise SarvamPlatformError(f"Sarvam returned HTTP {response.status_code}.")
        return response

    def _analytics(self) -> str:
        s = self._settings
        return f"/api/analytics/v1/{s.sarvam_org_id}/{s.sarvam_workspace_id}/{s.sarvam_app_id}"

    def add_to_campaign(self, phone: str, contact_name: str = "") -> None:
        """Queue one number on the running campaign. Sarvam dials within its schedule."""
        s = self._settings
        user: Dict[str, Any] = {"user_phone_number": phone}
        if contact_name:
            user["user_identifier"] = contact_name
        self._request(
            "POST",
            f"/api/scheduling/v1/orgs/{s.sarvam_org_id}/workspaces/{s.sarvam_workspace_id}"
            f"/campaigns/{s.sarvam_campaign_id}/cohorts/stream",
            json={"name": f"diya-{uuid.uuid4().hex[:16]}", "users": [user]},
        )

    def list_interactions(self, start: datetime, end: datetime) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        while True:
            data = self._request(
                "GET",
                f"{self._analytics()}/interactions",
                params={
                    "start_datetime": start.isoformat(),
                    "end_datetime": end.isoformat(),
                    "include_transcript": "true",
                    "limit": _PAGE,
                    "offset": len(items),
                },
            ).json()
            page = data.get("items", [])
            items.extend(page)
            if not page or len(items) >= int(data.get("total", 0)):
                return items

    def download_recording(self, interaction_id: str) -> Optional[bytes]:
        """Return the call audio (WAV), or None if Sarvam has no recording yet."""
        if not _INTERACTION_ID.match(interaction_id):
            return None
        try:
            with self._http.stream("GET", f"{self._analytics()}/recordings/{quote(interaction_id, safe='/')}") as response:
                if response.status_code == 404:
                    return None
                if not response.is_success:
                    raise SarvamPlatformError(f"Sarvam returned HTTP {response.status_code}.")
                audio = bytearray()
                for chunk in response.iter_bytes():
                    audio.extend(chunk)
                    if len(audio) > MAX_DOWNLOAD_BYTES:
                        return None
                return bytes(audio)
        except httpx.HTTPError as exc:
            raise SarvamPlatformError(f"Sarvam could not be reached ({type(exc).__name__}).") from None
