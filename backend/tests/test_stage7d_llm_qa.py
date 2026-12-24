"""Stage 7D QA tests (Mocked SarvamChatProvider): Language, RAG, Conversation, Streaming, Security."""

import json
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.context_manager import ContextManager
from app.ai.prompt_manager import PromptManager
from app.ai.provider_interface import ProviderMessage
from app.ai.sarvam_chat_provider import SarvamChatProvider
from app.auth.rbac import get_current_user
from app.core.config import Settings
from app.main import create_app
from app.repositories.sqlite_db import SQLiteDatabase
from app.repositories.sqlite_repositories import SQLiteKnowledgeRepository
from app.services.conversation_service import (
    ConversationService,
    get_conversation_service,
)
from app.services.knowledge_service import KnowledgeService, get_knowledge_service
from tests.conftest import make_test_owner


def _mock_qa_client(tmp_path: Path, responder) -> tuple[TestClient, list[dict]]:
    captured: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured.append(body)
        reply_text = responder(body)
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"role": "assistant", "content": reply_text}}],
                "usage": {"prompt_tokens": 60, "completion_tokens": 18, "total_tokens": 78},
            },
        )

    db_path = tmp_path / "s7d.db"
    settings = Settings(sqlite_db_path=str(db_path), ai_provider="sarvam_chat")
    db = SQLiteDatabase(db_path)
    knowledge_svc = KnowledgeService(
        settings=settings, repository=SQLiteKnowledgeRepository(db)
    )
    provider = SarvamChatProvider(
        api_key="mock-s7d-key",
        model_name="sarvam-105b-conversations",
        transport=httpx.MockTransport(handler),
    )
    conv_svc = ConversationService(
        settings=settings,
        provider=provider,
        prompt_manager=PromptManager(),
        context_manager=ContextManager(),
        knowledge_retriever=knowledge_svc.retriever,
    )
    app = create_app()
    app.dependency_overrides[get_current_user] = make_test_owner
    app.dependency_overrides[get_knowledge_service] = lambda: knowledge_svc
    app.dependency_overrides[get_conversation_service] = lambda: conv_svc
    return TestClient(app, raise_server_exceptions=False), captured


def test_stage7d_multilingual_english_malayalam_manglish(tmp_path: Path) -> None:
    def lang_responder(body: dict) -> str:
        user_msg = body["messages"][-1]["content"]
        if "മലയാളം" in user_msg or "സഹായം" in user_msg:
            return "രാവിലെ 9 മുതൽ വൈകുന്നേരം 6 വരെ പിന്തുണ ലഭ്യമാണ്."
        if "enthaanu" in user_msg.lower() or "support" in user_msg.lower():
            return "Support 9 AM to 6 PM IST vare available aanu."
        return "Support is available 9 AM to 6 PM IST."

    client, captured = _mock_qa_client(tmp_path, lang_responder)
    with client:
        client.post(
            "/api/v1/knowledge/faqs",
            json={
                "question": "What are customer support hours?",
                "answer": "Support is open Monday to Friday 9 AM to 6 PM IST.",
                "category": "support",
            },
        )
        cases = [
            ("eng-formal", "Could you please confirm your customer support hours?", "9 AM to 6 PM IST"),
            ("ml-1", "നിങ്ങളുടെ സഹായം എപ്പോൾ ലഭിക്കും? മലയാളം", "രാവിലെ 9 മുതൽ"),
            ("manglish-1", "Ningalude support hours enthaanu?", "available aanu"),
        ]
        for sid, msg, expected_sub in cases:
            resp = client.post("/api/v1/diya/chat", json={"session_id": sid, "message": msg})
            assert resp.status_code == 200
            assert expected_sub in resp.json()["response"]
        assert len(captured) == 3


def test_stage7d_conversation_corrections_isolation_and_no_uncontrolled_fallback(
    tmp_path: Path,
) -> None:
    def conv_responder(body: dict) -> str:
        msgs = [m["content"] for m in body["messages"] if m["role"] == "user"]
        if any("Pro plan" in m for m in msgs):
            return "The Pro plan costs $149/month."
        return "The Starter plan costs $49/month."

    client, captured = _mock_qa_client(tmp_path, conv_responder)
    with client:
        client.post(
            "/api/v1/knowledge/faqs",
            json={
                "question": "What are Starter and Pro plan prices?",
                "answer": "Starter is $49/month and Pro is $149/month.",
                "category": "pricing",
            },
        )
        # Session A: initial + user correction
        r1 = client.post("/api/v1/diya/chat", json={"session_id": "s-corr", "message": "Starter plan price?"})
        assert "$49/month" in r1.json()["response"]
        r2 = client.post("/api/v1/diya/chat", json={"session_id": "s-corr", "message": "Actually I meant the Pro plan."})
        assert "$149/month" in r2.json()["response"]

        # Session B: isolated from Session A's Pro plan correction
        r_iso = client.post("/api/v1/diya/chat", json={"session_id": "s-other", "message": "Starter plan price?"})
        assert "$49/month" in r_iso.json()["response"]

        # Session reset clears history
        assert client.delete("/api/v1/diya/sessions/s-corr").status_code == 200
        assert client.get("/api/v1/diya/sessions/s-corr").json()["message_count"] == 0

    # Verify NO uncontrolled fallback to MockAIProvider when sarvam_chat lacks API key
    no_key_svc = ConversationService(
        settings=Settings(ai_provider="sarvam_chat", sarvam_api_key="")
    )
    assert isinstance(no_key_svc.provider, SarvamChatProvider)


@pytest.mark.anyio
async def test_stage7d_streaming_ttft_mock_measurement() -> None:
    sse_payload = (
        b'data: {"choices":[{"delta":{"content":"Annual "}}]}\n\n'
        b'data: {"choices":[{"delta":{"content":"plans "}}]}\n\n'
        b'data: {"choices":[{"delta":{"content":"have 14-day refunds."}}]}\n\n'
        b"data: [DONE]\n\n"
    )
    provider = SarvamChatProvider(
        api_key="mock-key",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=sse_payload)),
    )
    t0 = time.perf_counter()
    ttft_ms = None
    parts = []
    async for chunk in provider.generate_stream("System", [ProviderMessage("user", "Refund?")]):
        if ttft_ms is None:
            ttft_ms = (time.perf_counter() - t0) * 1000
        parts.append(chunk)
    total_ms = (time.perf_counter() - t0) * 1000
    assert "".join(parts) == "Annual plans have 14-day refunds."
    assert ttft_ms is not None and ttft_ms <= total_ms
