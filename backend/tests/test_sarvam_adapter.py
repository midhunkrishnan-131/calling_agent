"""Unit and integration tests for SarvamConversationAdapter and MockSarvamProvider."""

from pathlib import Path

import pytest

from app.ai.context_manager import ContextManager
from app.ai.prompt_manager import PromptManager
from app.core.config import Settings
from app.integrations.sarvam.adapter import MockSarvamProvider, SarvamConversationAdapter
from app.integrations.sarvam.authentication import SarvamAuthProvider
from app.integrations.sarvam.exceptions import (
    SarvamAuthError,
    SarvamClientError,
    SarvamInvalidResponseError,
    SarvamTimeoutError,
    WebhookValidationError,
)
from app.integrations.sarvam.schemas import (
    SarvamOnEndRequest,
    SarvamOnStartRequest,
    SarvamToolQueryRequest,
    SarvamTranscriptTurn,
)
from app.integrations.sarvam.webhook_handler import SarvamWebhookHandler
from app.services.knowledge_service import KnowledgeService


def test_sarvam_auth_provider_masks_secrets() -> None:
    auth = SarvamAuthProvider("super-secret-sarvam-key")
    assert auth.is_configured() is True
    assert "super-secret-sarvam-key" not in repr(auth)
    headers = auth.get_headers()
    assert headers["api-subscription-key"] == "super-secret-sarvam-key"

    empty_auth = SarvamAuthProvider("   ")
    assert empty_auth.is_configured() is False
    with pytest.raises(SarvamAuthError):
        empty_auth.get_headers()


@pytest.mark.anyio
async def test_mock_sarvam_provider_all_scenarios() -> None:
    ok_provider = MockSarvamProvider(scenario="success")
    transcript = await ok_provider.fetch_transcript("int-ok-1")
    assert transcript.interaction_id == "int-ok-1"
    assert len(transcript.messages) == 2

    with pytest.raises(SarvamClientError):
        await MockSarvamProvider(scenario="failure").fetch_transcript("int-fail")

    with pytest.raises(SarvamTimeoutError):
        await MockSarvamProvider(scenario="timeout").fetch_transcript("int-to")

    with pytest.raises(SarvamInvalidResponseError):
        await MockSarvamProvider(scenario="invalid_response").fetch_transcript("int-bad")

    first = ok_provider.simulate_on_end_webhook("int-wh-1", "completed")
    second = ok_provider.simulate_on_end_webhook("int-wh-1", "completed")
    assert first["duplicate"] is False
    assert second["duplicate"] is True


def test_sarvam_adapter_connects_prompt_knowledge_and_context(tmp_path: Path) -> None:
    settings = Settings(
        knowledge_store_path=str(tmp_path / "knowledge_store.json"),
        prompts_store_path=str(tmp_path / "prompts.json"),
    )
    knowledge_svc = KnowledgeService(settings=settings)
    knowledge_svc.create_faq(
        question="What is NovaCloud uptime?",
        answer="NovaCloud guarantees 99.9% uptime.",
        category="sla",
    )
    context_mgr = ContextManager(max_history_messages=10)
    adapter = SarvamConversationAdapter(
        settings=settings,
        prompt_manager=PromptManager(store_path=settings.prompts_store_path),
        knowledge_retriever=knowledge_svc.retriever,
        context_manager=context_mgr,
    )

    on_start = adapter.build_on_start_variables(
        SarvamOnStartRequest(interaction_id="voice-sess-1", language_name="English")
    )
    assert on_start["duplicate"] is False
    assert "diya_identity" in on_start["agent_variables"]

    tool_res = adapter.execute_tool_query(
        SarvamToolQueryRequest(interaction_id="voice-sess-1", query="NovaCloud uptime")
    )
    assert tool_res["grounded"] is True
    assert "99.9% uptime" in tool_res["answer_context"]

    on_end = adapter.ingest_on_end_transcript(
        SarvamOnEndRequest(
            interaction_id="voice-sess-1",
            status="completed",
            duration=30.0,
            interaction_transcript=[
                SarvamTranscriptTurn(turn_id=1, role="user", content="NovaCloud uptime?"),
                SarvamTranscriptTurn(turn_id=2, role="assistant", content="99.9% uptime."),
            ],
        )
    )
    assert on_end["turns_recorded"] == 2
    assert len(context_mgr.get_history("voice-sess-1")) == 2


def test_sarvam_webhook_handler_rejects_missing_signature() -> None:
    handler = SarvamWebhookHandler(webhook_secret="my-secret")
    with pytest.raises(WebhookValidationError):
        handler.verify(b'{"interaction_id": "1"}', None)
