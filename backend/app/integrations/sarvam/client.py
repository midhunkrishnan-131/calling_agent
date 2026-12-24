"""Sarvam AI HTTP client with timeout, exponential backoff retries, and validation."""

import asyncio
from typing import Any, Dict, Optional

import httpx

from app.ai.context_manager import ContextManager
from app.ai.prompt_manager import PromptManager
from app.core.config import Settings
from app.core.logging import get_logger
from app.integrations.sarvam.adapter import SarvamConversationAdapter
from app.integrations.sarvam.authentication import SarvamAuthProvider
from app.integrations.sarvam.config import SarvamConfig
from app.integrations.sarvam.exceptions import (
    SarvamClientError,
    SarvamInvalidResponseError,
    SarvamTimeoutError,
)
from app.integrations.sarvam.schemas import (
    SarvamOnEndRequest,
    SarvamOnStartRequest,
    SarvamToolQueryRequest,
    SarvamTranscriptResponse,
)
from app.integrations.sarvam.webhook_handler import EventDeduplicator
from app.knowledge.retriever import KnowledgeRetriever
from app.services.call_service import get_call_service

logger = get_logger("diya.integrations.sarvam")


class SarvamHttpClient:
    """Async HTTP client for verified Sarvam APIs with timeout, retry, and validation."""

    def __init__(
        self,
        config: SarvamConfig,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._config = config
        self._auth = SarvamAuthProvider(config.api_key)
        self._transport = transport

    async def get_interaction_transcript(
        self,
        org_id: str,
        workspace_id: str,
        app_id: str,
        interaction_id: str,
    ) -> Dict[str, Any]:
        """Fetch call transcript from Sarvam Analytics API with safe retries."""
        path = (
            f"/v1/organizations/{org_id}/workspaces/{workspace_id}"
            f"/apps/{app_id}/interactions/{interaction_id}/transcript"
        )
        data = await self._request_with_retry("GET", path)
        validated = SarvamTranscriptResponse.model_validate(data)
        return validated.model_dump()

    async def _request_with_retry(
        self,
        method: str,
        path: str,
        json_payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        headers = self._auth.get_headers()
        url = f"{self._config.base_url}{path}"
        attempts = self._config.max_retries + 1
        last_exc: Optional[Exception] = None

        async with httpx.AsyncClient(
            timeout=self._config.timeout_seconds,
            transport=self._transport,
        ) as client:
            for attempt in range(1, attempts + 1):
                try:
                    response = await client.request(
                        method=method,
                        url=url,
                        headers=headers,
                        json=json_payload,
                    )
                    if response.status_code >= 500 and attempt < attempts:
                        delay = self._config.backoff_base_seconds * (2 ** (attempt - 1))
                        logger.warning(
                            "Sarvam transient 5xx error; retrying",
                            extra={"path": path, "status_code": response.status_code},
                        )
                        if delay > 0:
                            await asyncio.sleep(delay)
                        continue
                    if response.status_code >= 400:
                        raise SarvamClientError(
                            f"Sarvam API returned HTTP {response.status_code}."
                        )
                    try:
                        data = response.json()
                    except ValueError as exc:
                        raise SarvamInvalidResponseError(
                            "Sarvam API returned malformed JSON."
                        ) from exc
                    if not isinstance(data, dict):
                        raise SarvamInvalidResponseError(
                            "Sarvam API response must be a JSON object."
                        )
                    return data
                except httpx.TimeoutException as exc:
                    last_exc = exc
                    logger.warning("Sarvam request timed out", extra={"path": path})
                    if attempt >= attempts:
                        raise SarvamTimeoutError(
                            "Sarvam API request timed out."
                        ) from exc
                    delay = self._config.backoff_base_seconds * (2 ** (attempt - 1))
                    if delay > 0:
                        await asyncio.sleep(delay)
                except httpx.TransportError as exc:
                    last_exc = exc
                    logger.warning("Sarvam transport failure", extra={"path": path})
                    if attempt >= attempts:
                        raise SarvamClientError(
                            "Sarvam API request failed to connect."
                        ) from exc
                    delay = self._config.backoff_base_seconds * (2 ** (attempt - 1))
                    if delay > 0:
                        await asyncio.sleep(delay)

        raise SarvamClientError("Sarvam API request failed.") from last_exc


class SarvamIntegrationService:
    """Service wrapper delegating Sarvam webhook handling to SarvamConversationAdapter."""

    def __init__(
        self,
        settings: Settings | None = None,
        prompt_manager: PromptManager | None = None,
        knowledge_retriever: KnowledgeRetriever | None = None,
        context_manager: ContextManager | None = None,
        deduplicator: EventDeduplicator | None = None,
    ) -> None:
        self._adapter = SarvamConversationAdapter(
            settings=settings,
            prompt_manager=prompt_manager,
            knowledge_retriever=knowledge_retriever,
            context_manager=context_manager,
            deduplicator=deduplicator,
        )
        self.config = self._adapter.config

    def handle_on_start(self, payload: SarvamOnStartRequest) -> Dict[str, Any]:
        response = self._adapter.build_on_start_variables(payload)
        self._log_call(
            lambda calls: calls.record_started(payload.interaction_id, payload.caller_number or "")
        )
        return response

    @staticmethod
    def _log_call(save) -> None:
        """A storage problem must not break the live call; it is logged instead."""
        try:
            save(get_call_service())
        except Exception as exc:
            logger.error(f"Could not save call record ({type(exc).__name__})")

    def handle_tool_query(self, payload: SarvamToolQueryRequest) -> Dict[str, Any]:
        return self._adapter.execute_tool_query(payload)

    def handle_on_end(self, payload: SarvamOnEndRequest) -> Dict[str, Any]:
        response = self._adapter.ingest_on_end_transcript(payload)
        self._log_call(
            lambda calls: calls.record_ended(
                payload.interaction_id,
                payload.status,
                payload.duration,
                [{"role": t.role, "content": t.content} for t in payload.interaction_transcript],
                payload.caller_number or "",
                payload.recording_url or "",
            )
        )
        return response
