"""Tests for the Diya AI 2.0 Conversation Engine and session endpoints."""

import pytest
from fastapi.testclient import TestClient

from app.ai.context_manager import ContextError, ContextManager
from app.ai.prompt_manager import PromptManager
from app.ai.provider_interface import (
    AIProvider,
    AIProviderError,
    ProviderMessage,
    ProviderResponse,
    SarvamAIProviderStub,
)
from app.auth.rbac import get_current_user
from app.main import create_app
from app.services.conversation_service import (
    ConversationService,
    get_conversation_service,
)
from tests.conftest import make_test_owner


def _fresh_client_with_service(service: ConversationService | None = None) -> TestClient:
    app = create_app()
    local_service = service or ConversationService()
    app.dependency_overrides[get_current_user] = make_test_owner
    app.dependency_overrides[get_conversation_service] = lambda: local_service
    return TestClient(app, raise_server_exceptions=False)


def test_prompt_manager_loads_all_sections() -> None:
    manager = PromptManager()
    prompt = manager.build_system_prompt()

    assert "Identity:" in prompt
    assert "Business Information:" in prompt
    assert "Communication Rules:" in prompt
    assert "Language Instructions:" in prompt
    assert "Response Tone:" in prompt
    assert "Safety Instructions:" in prompt


def test_new_conversation_and_continue_existing() -> None:
    with _fresh_client_with_service() as client:
        first = client.post(
            "/api/v1/diya/chat",
            json={"session_id": "conv-001", "message": "What services do you provide?"},
        )
        assert first.status_code == 200
        first_body = first.json()
        assert first_body["success"] is True
        assert first_body["session_id"] == "conv-001"
        assert first_body["provider"] == "mock"
        assert "Mock response from Diya" in first_body["response"]

        second = client.post(
            "/api/v1/diya/chat",
            json={"session_id": "conv-001", "message": "Tell me more"},
        )
        assert second.status_code == 200
        second_body = second.json()
        assert second_body["success"] is True
        assert "turn 2" in second_body["response"]


def test_context_history_and_window_limit() -> None:
    service = ConversationService(context_manager=ContextManager(max_history_messages=2))
    with _fresh_client_with_service(service) as client:
        client.post("/api/v1/diya/chat", json={"session_id": "win-1", "message": "First"})
        client.post("/api/v1/diya/chat", json={"session_id": "win-1", "message": "Second"})

        history_resp = client.get("/api/v1/diya/sessions/win-1")
        assert history_resp.status_code == 200
        body = history_resp.json()
        assert body["success"] is True
        assert body["session_id"] == "win-1"
        assert body["message_count"] == 2
        assert body["messages"][0]["role"] == "user"
        assert body["messages"][0]["content"] == "Second"
        assert body["messages"][1]["role"] == "assistant"
        assert "timestamp" in body["messages"][0]


def test_session_reset_clears_history() -> None:
    with _fresh_client_with_service() as client:
        client.post("/api/v1/diya/chat", json={"session_id": "reset-1", "message": "Hello"})

        before = client.get("/api/v1/diya/sessions/reset-1")
        assert before.json()["message_count"] == 2

        reset = client.delete("/api/v1/diya/sessions/reset-1")
        assert reset.status_code == 200
        assert reset.json()["success"] is True

        after = client.get("/api/v1/diya/sessions/reset-1")
        assert after.status_code == 200
        assert after.json()["message_count"] == 0
        assert after.json()["messages"] == []


def test_provider_failure_returns_clean_error() -> None:
    class FailingProvider(AIProvider):
        provider_name = "failing-mock"

        async def generate_response(
            self, system_instructions: str, messages: list[ProviderMessage]
        ) -> ProviderResponse:
            raise AIProviderError("Simulated upstream outage", provider=self.provider_name)

    service = ConversationService(provider=FailingProvider())
    with _fresh_client_with_service(service) as client:
        resp = client.post(
            "/api/v1/diya/chat",
            json={"session_id": "err-1", "message": "Hello"},
        )

    assert resp.status_code == 502
    body = resp.json()
    assert body == {
        "success": False,
        "error": {
            "code": "AI_PROVIDER_ERROR",
            "message": "The AI provider failed to generate a response.",
        },
    }
    assert "Traceback" not in resp.text


def test_invalid_provider_response_returns_clean_error() -> None:
    class EmptyProvider(AIProvider):
        provider_name = "empty-mock"

        async def generate_response(
            self, system_instructions: str, messages: list[ProviderMessage]
        ) -> ProviderResponse:
            return ProviderResponse(content="   ", provider=self.provider_name)

    service = ConversationService(provider=EmptyProvider())
    with _fresh_client_with_service(service) as client:
        resp = client.post(
            "/api/v1/diya/chat",
            json={"session_id": "err-2", "message": "Hello"},
        )

    assert resp.status_code == 502
    assert resp.json()["error"]["code"] == "INVALID_AI_RESPONSE"


def test_invalid_chat_inputs_are_rejected() -> None:
    with _fresh_client_with_service() as client:
        empty_msg = client.post(
            "/api/v1/diya/chat",
            json={"session_id": "s1", "message": "   "},
        )
        assert empty_msg.status_code == 422
        assert empty_msg.json()["error"]["code"] == "VALIDATION_ERROR"

        missing_sid = client.post(
            "/api/v1/diya/chat",
            json={"message": "Hello"},
        )
        assert missing_sid.status_code == 422
        assert missing_sid.json()["error"]["code"] == "VALIDATION_ERROR"


def test_context_manager_rejects_empty_session_id() -> None:
    cm = ContextManager()
    with pytest.raises(ContextError):
        cm.get_history("   ")


@pytest.mark.anyio
async def test_sarvam_stub_raises_provider_error_without_external_calls() -> None:
    stub = SarvamAIProviderStub()
    with pytest.raises(AIProviderError):
        await stub.generate_response(
            system_instructions="Test",
            messages=[ProviderMessage(role="user", content="Hi")],
        )
