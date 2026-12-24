"""Sarvam AI Voice Agent webhook routes (local mock/staging integration)."""

from functools import lru_cache
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, Request

from app.integrations.sarvam.client import SarvamIntegrationService
from app.integrations.sarvam.webhooks import (
    SarvamOnEndRequest,
    SarvamOnStartRequest,
    SarvamToolQueryRequest,
    verify_sarvam_signature,
)

router = APIRouter(prefix="/api/v1/integrations/sarvam", tags=["sarvam-integration"])


@lru_cache
def get_sarvam_integration_service() -> SarvamIntegrationService:
    """Return shared SarvamIntegrationService instance."""
    return SarvamIntegrationService()


async def _verify_and_parse(
    request: Request,
    schema_cls: Any,
    signature: Optional[str],
    webhook_secret: str,
):
    raw_body = await request.body()
    verify_sarvam_signature(raw_body, signature, webhook_secret)
    return schema_cls.model_validate_json(raw_body)


@router.post("/webhooks/on-start")
async def sarvam_on_start_webhook(
    request: Request,
    x_sarvam_signature: Optional[str] = Header(default=None),
    service: SarvamIntegrationService = Depends(get_sarvam_integration_service),
) -> Dict[str, Any]:
    """Handle Sarvam `on_start` webhook to inject Diya prompt variables."""
    payload = await _verify_and_parse(
        request,
        SarvamOnStartRequest,
        x_sarvam_signature,
        service.config.webhook_secret,
    )
    return service.handle_on_start(payload)


@router.post("/webhooks/tool-query")
async def sarvam_tool_query_webhook(
    request: Request,
    x_sarvam_signature: Optional[str] = Header(default=None),
    service: SarvamIntegrationService = Depends(get_sarvam_integration_service),
) -> Dict[str, Any]:
    """Handle Sarvam mid-call `run` tool webhook for Diya RAG retrieval."""
    payload = await _verify_and_parse(
        request,
        SarvamToolQueryRequest,
        x_sarvam_signature,
        service.config.webhook_secret,
    )
    return service.handle_tool_query(payload)


@router.post("/webhooks/on-end")
async def sarvam_on_end_webhook(
    request: Request,
    x_sarvam_signature: Optional[str] = Header(default=None),
    service: SarvamIntegrationService = Depends(get_sarvam_integration_service),
) -> Dict[str, Any]:
    """Handle Sarvam `on_end` post-call webhook with duplicate protection."""
    payload = await _verify_and_parse(
        request,
        SarvamOnEndRequest,
        x_sarvam_signature,
        service.config.webhook_secret,
    )
    return service.handle_on_end(payload)
