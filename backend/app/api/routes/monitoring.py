"""Protected local monitoring, metrics, and alert routes (Stage 7H)."""

import time
from collections import deque
from pathlib import Path
from typing import Any, Deque, Dict

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.auth.rbac import get_current_user, require_roles
from app.core.config import Settings, _is_missing_or_placeholder, get_settings
from app.core.error_log import get_error_log_store
from app.core.logging import get_recent_safe_errors
from app.monitoring import (
    get_alert_evaluator,
    get_api_metrics,
    get_rag_metrics,
    get_system_monitor,
    get_voice_metrics,
)
from app.repositories import factory
from app.repositories.auth_repository import AdminAccount
from app.services.conversation_service import get_conversation_service

router = APIRouter(prefix="/api/v1/monitoring", tags=["monitoring"])


def _collect_all(settings: Settings) -> Dict[str, Any]:
    api_snap = get_api_metrics().snapshot()
    llm_snap = get_conversation_service().get_llm_metrics()
    rag_snap = get_rag_metrics().snapshot()
    voice_snap = get_voice_metrics().snapshot()
    remote = settings.storage_backend == "supabase"
    sys_snap = get_system_monitor().snapshot(
        settings.sqlite_db_path,
        remote_check=(lambda: factory.check_supabase(settings)) if remote else None,
    )
    alerts = get_alert_evaluator().evaluate(api_snap, llm_snap, rag_snap, voice_snap, sys_snap)

    if settings.ai_provider == "mock":
        provider_status = "mock_available"
    elif settings.ai_provider == "sarvam_chat":
        provider_status = (
            "sarvam_not_configured"
            if _is_missing_or_placeholder(settings.sarvam_api_key)
            else "sarvam_configured"
        )
    else:
        provider_status = "unknown_provider"

    backup_dir = Path(settings.sqlite_db_path).parent / "backups"
    # Local backup files say nothing about Supabase data.
    backups = (
        sorted(backup_dir.glob("*_backup_*.db"), reverse=True)
        if backup_dir.exists() and not remote
        else []
    )
    last_backup_at = backups[0].stat().st_mtime if backups else None

    return {
        "provider_status": provider_status,
        "live_inference_verified": False,
        "api": api_snap,
        "llm": llm_snap,
        "rag": rag_snap,
        "voice": voice_snap,
        "system": sys_snap,
        "recovery": {
            "database_healthy": sys_snap.get("database_ok", False),
            "last_backup_present": bool(backups),
            "last_backup_timestamp": last_backup_at,
            "memory_status": sys_snap.get("process_memory_status", "unknown"),
        },
        "alerts": alerts,
    }


@router.get(
    "/summary",
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def get_monitoring_summary(
    current_user: AdminAccount = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    """Return full monitoring summary (recent error details restricted to owner/admin)."""
    data = _collect_all(settings)
    data["recent_errors"] = (
        get_recent_safe_errors(20) if current_user.role in {"owner", "admin"} else []
    )
    return {"success": True, "monitoring": data}


@router.get(
    "/metrics",
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def get_monitoring_metrics(
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    """Return bounded API, LLM, RAG, Voice, and System metrics."""
    data = _collect_all(settings)
    data.pop("alerts", None)
    return {"success": True, "metrics": data}


@router.get(
    "/alerts",
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def get_monitoring_alerts(
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    """Evaluate and return active local alert rules."""
    data = _collect_all(settings)
    return {"success": True, "alerts": data["alerts"], "total": len(data["alerts"])}


# Cap on browser reports so a looping page script cannot flood the log.
_CLIENT_REPORTS_PER_MINUTE = 60
_client_report_times: Deque[float] = deque()


class ClientErrorReport(BaseModel):
    """An error caught by the dashboard in the browser."""

    code: str = Field(default="BROWSER_ERROR", max_length=100)
    message: str = Field(min_length=1, max_length=1000)
    detail: str = Field(default="", max_length=6000)
    page: str = Field(default="", max_length=100)
    occurred_at: str = Field(default="", max_length=40)


@router.get("/errors", dependencies=[Depends(require_roles("owner", "admin"))])
async def list_error_logs(
    limit: int = Query(default=200, ge=1, le=1000),
    level: str = Query(default="", pattern="^(|error|warning)$"),
    source: str = Query(default="", pattern="^(|server|request|browser)$"),
    search: str = Query(default="", max_length=100),
) -> Dict[str, Any]:
    """Return recorded errors, newest first."""
    errors = get_error_log_store().list(limit=limit, level=level, source=source, search=search)
    return {"success": True, "errors": errors, "total": len(errors)}


@router.delete("/errors", dependencies=[Depends(require_roles("owner"))])
async def clear_error_logs() -> Dict[str, Any]:
    """Delete all recorded errors (owner only)."""
    return {"success": True, "removed": get_error_log_store().clear()}


@router.post("/client-errors")
async def report_client_error(
    report: ClientErrorReport,
    current_user: AdminAccount = Depends(get_current_user),
) -> Dict[str, Any]:
    """Record an error that happened in the signed-in user's browser."""
    now = time.monotonic()
    while _client_report_times and now - _client_report_times[0] > 60:
        _client_report_times.popleft()
    if len(_client_report_times) >= _CLIENT_REPORTS_PER_MINUTE:
        return {"success": True, "recorded": False}
    _client_report_times.append(now)
    detail = report.detail
    if report.occurred_at:
        detail = f"Occurred in browser at {report.occurred_at}\n{detail}"
    get_error_log_store().add(
        source="browser",
        level="error",
        code=report.code,
        message=report.message,
        path=report.page,
        detail=detail,
        user=current_user.username,
    )
    return {"success": True, "recorded": True}
