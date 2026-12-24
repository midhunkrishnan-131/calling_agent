"""Tests for the modular Sarvam AI adapter, webhooks, retries, and RAG integration."""

import hashlib
import hmac
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.prompt_manager import PromptManager
from app.api.routes.sarvam import get_sarvam_integration_service
from app.auth.rbac import get_current_user
from app.core.config import Settings
from app.integrations.sarvam.client import (
    SarvamClientError,
    SarvamHttpClient,
    SarvamIntegrationService,
)
from app.integrations.sarvam.config import SarvamAuthError, SarvamConfig
from app.main import create_app
from app.services.knowledge_service import KnowledgeService, get_knowledge_service
from tests.conftest import make_test_owner

TEST_WEBHOOK_SECRET = "test-sarvam-webhook-secret"


def _sign(body_bytes: bytes, secret: str = TEST_WEBHOOK_SECRET) -> str:
    return hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()


def _isolated_sarvam_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        knowledge_store_path=str(tmp_path / "knowledge_store.json"),
        prompts_store_path=str(tmp_path / "prompts.json"),
        sarvam_webhook_secret=TEST_WEBHOOK_SECRET,
    )
    knowledge_svc = KnowledgeService(settings=settings)
    sarvam_svc = SarvamIntegrationService(
        settings=settings,
        prompt_manager=PromptManager(store_path=settings.prompts_store_path),
        knowledge_retriever=knowledge_svc.retriever,
    )
    app = create_app()
    app.dependency_overrides[get_current_user] = make_test_owner
    app.dependency_overrides[get_knowledge_service] = lambda: knowledge_svc
    app.dependency_overrides[get_sarvam_integration_service] = lambda: sarvam_svc
    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.anyio
async def test_mock_sarvam_http_request_and_retry_on_5xx() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        assert request.headers.get("api-subscription-key") == "mock-key-only"
        if attempts == 1:
            return httpx.Response(503, json={"error": "temporary"})
        return httpx.Response(
            200,
            json={"interaction_id": "int-123", "messages": [{"role": "user", "content": "Hi"}]},
        )

    cfg = SarvamConfig(api_key="mock-key-only", webhook_secret="", max_retries=1)
    client = SarvamHttpClient(cfg, transport=httpx.MockTransport(handler))
    result = await client.get_interaction_transcript("org1", "ws1", "app1", "int-123")

    assert attempts == 2
    assert result["interaction_id"] == "int-123"
    assert "mock-key-only" not in repr(cfg)


@pytest.mark.anyio
async def test_sarvam_provider_timeout_and_malformed_response() -> None:
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Simulated Sarvam timeout")

    cfg = SarvamConfig(api_key="mock-key", webhook_secret="", max_retries=1)
    timeout_client = SarvamHttpClient(cfg, transport=httpx.MockTransport(timeout_handler))
    with pytest.raises(SarvamClientError, match="timed out"):
        await timeout_client.get_interaction_transcript("o", "w", "a", "i")

    def malformed_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"<html>not-json</html>")

    bad_client = SarvamHttpClient(cfg, transport=httpx.MockTransport(malformed_handler))
    with pytest.raises(SarvamClientError, match="malformed JSON"):
        await bad_client.get_interaction_transcript("o", "w", "a", "i")

    no_key_client = SarvamHttpClient(SarvamConfig(api_key="", webhook_secret=""))
    with pytest.raises(SarvamAuthError):
        await no_key_client.get_interaction_transcript("o", "w", "a", "i")


def test_sarvam_webhooks_rag_and_duplicate_handling(tmp_path: Path) -> None:
    with _isolated_sarvam_client(tmp_path) as client:
        # 1. Valid on_start webhook
        start_body = json.dumps(
            {"interaction_id": "call-001", "language_name": "English"}
        ).encode("utf-8")
        r_start = client.post(
            "/api/v1/integrations/sarvam/webhooks/on-start",
            content=start_body,
            headers={
                "Content-Type": "application/json",
                "x-sarvam-signature": _sign(start_body),
            },
        )
        assert r_start.status_code == 200
        assert r_start.json()["duplicate"] is False
        assert "diya_identity" in r_start.json()["agent_variables"]

        # Duplicate on_start
        r_start_dup = client.post(
            "/api/v1/integrations/sarvam/webhooks/on-start",
            content=start_body,
            headers={
                "Content-Type": "application/json",
                "x-sarvam-signature": _sign(start_body),
            },
        )
        assert r_start_dup.status_code == 200
        assert r_start_dup.json()["duplicate"] is True

        # 2. Missing knowledge in tool-query
        miss_body = json.dumps(
            {"interaction_id": "call-001", "query": "What is the CEO favorite color?"}
        ).encode("utf-8")
        r_miss = client.post(
            "/api/v1/integrations/sarvam/webhooks/tool-query",
            content=miss_body,
            headers={
                "Content-Type": "application/json",
                "x-sarvam-signature": _sign(miss_body),
            },
        )
        assert r_miss.status_code == 200
        assert r_miss.json()["grounded"] is False

        # 3. Add FAQ and verify RAG retrieval via tool-query
        client.post(
            "/api/v1/knowledge/faqs",
            json={
                "question": "What are Veloce support hours?",
                "answer": "Support is open 9 AM to 6 PM IST.",
                "category": "support",
            },
        )
        hit_body = json.dumps(
            {"interaction_id": "call-001", "query": "Veloce support hours"}
        ).encode("utf-8")
        r_hit = client.post(
            "/api/v1/integrations/sarvam/webhooks/tool-query",
            content=hit_body,
            headers={
                "Content-Type": "application/json",
                "x-sarvam-signature": _sign(hit_body),
            },
        )
        assert r_hit.status_code == 200
        assert r_hit.json()["grounded"] is True
        assert "9 AM to 6 PM IST" in r_hit.json()["answer_context"]

        # 4. Valid on_end webhook + duplicate check
        end_body = json.dumps(
            {
                "interaction_id": "call-001",
                "status": "completed",
                "duration": 42.5,
                "interaction_transcript": [
                    {"turn_id": 1, "role": "user", "content": "Support hours?"},
                    {"turn_id": 2, "role": "assistant", "content": "9 AM to 6 PM IST."},
                ],
            }
        ).encode("utf-8")
        r_end = client.post(
            "/api/v1/integrations/sarvam/webhooks/on-end",
            content=end_body,
            headers={
                "Content-Type": "application/json",
                "x-sarvam-signature": _sign(end_body),
            },
        )
        assert r_end.status_code == 200
        assert r_end.json()["turns_recorded"] == 2

        r_end_dup = client.post(
            "/api/v1/integrations/sarvam/webhooks/on-end",
            content=end_body,
            headers={
                "Content-Type": "application/json",
                "x-sarvam-signature": _sign(end_body),
            },
        )
        assert r_end_dup.json()["duplicate"] is True


def test_invalid_sarvam_webhook_rejected(tmp_path: Path) -> None:
    with _isolated_sarvam_client(tmp_path) as client:
        bad_sig = client.post(
            "/api/v1/integrations/sarvam/webhooks/on-start",
            json={"interaction_id": "call-bad"},
            headers={"x-sarvam-signature": "invalid-signature"},
        )
        assert bad_sig.status_code == 401
        assert bad_sig.json()["error"]["code"] == "WEBHOOK_VALIDATION_ERROR"

        bad_payload = json.dumps({"interaction_id": "   "}).encode("utf-8")
        invalid_body = client.post(
            "/api/v1/integrations/sarvam/webhooks/on-start",
            content=bad_payload,
            headers={
                "Content-Type": "application/json",
                "x-sarvam-signature": _sign(bad_payload),
            },
        )
        assert invalid_body.status_code == 422
        assert invalid_body.json()["error"]["code"] == "VALIDATION_ERROR"
