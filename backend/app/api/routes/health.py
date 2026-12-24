"""Health and readiness check routes."""

import asyncio
import sqlite3

from fastapi import APIRouter, Depends

from app.core.config import Settings, _is_missing_or_placeholder, get_settings
from app.monitoring import get_system_monitor
from app.repositories import factory
from app.schemas.health import HealthResponse, ReadinessResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service health status."""
    return HealthResponse(
        status="healthy",
        service=settings.app_name,
    )


@router.get("/ready", response_model=ReadinessResponse)
async def readiness_check(settings: Settings = Depends(get_settings)) -> ReadinessResponse:
    """Return operational readiness, database connectivity, and provider configuration state."""
    database_ok = True
    if settings.storage_backend == "sqlite":
        try:
            with sqlite3.connect(settings.sqlite_db_path, timeout=2.0) as conn:
                conn.execute("SELECT 1")
        except Exception:
            database_ok = False
    elif settings.storage_backend == "supabase":
        database_ok, _ = await asyncio.to_thread(factory.check_supabase, settings)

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

    overall_status = "ready" if database_ok else "degraded"
    ai_available = provider_status in {"mock_available", "sarvam_configured"}
    neural_available = settings.embedding_provider in {"neural", "fallback"}
    return ReadinessResponse(
        status=overall_status,
        service=settings.app_name,
        storage_backend=settings.storage_backend,
        database_ok=database_ok,
        ai_provider=settings.ai_provider,
        provider_status=provider_status,
        ai_provider_available=ai_available,
        neural_model_loaded=False,
        neural_model_available=neural_available,
        voice_simulation_available=True,
        startup_ms=get_system_monitor().startup_ms,
        live_inference_verified=False,
    )
