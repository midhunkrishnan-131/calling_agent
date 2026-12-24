"""Stage 3 comprehensive failure tests and RAG retrieval quality benchmarks."""

import asyncio
import sqlite3
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.context_manager import ContextManager
from app.ai.engine import ConversationEngine
from app.ai.mock_provider import MockAIProvider
from app.ai.prompt_manager import PromptManager
from app.ai.provider_interface import AIProvider, ProviderMessage, ProviderResponse
from app.auth.rbac import get_current_user
from app.core.config import Settings
from app.integrations.sarvam.client import SarvamClientError, SarvamHttpClient
from app.integrations.sarvam.config import SarvamConfig
from app.integrations.sarvam.exceptions import (
    SarvamInvalidResponseError,
    SarvamTimeoutError,
)
from app.main import create_app
from app.repositories.sqlite_db import SQLiteDatabase
from app.repositories.sqlite_repositories import SQLiteKnowledgeRepository
from app.services.conversation_service import (
    ConversationService,
    get_conversation_service,
)
from app.services.knowledge_service import KnowledgeService, get_knowledge_service
from tests.conftest import make_test_owner


def _stage3_client(tmp_path: Path, provider: AIProvider | None = None) -> TestClient:
    db_path = tmp_path / "stage3.db"
    settings = Settings(sqlite_db_path=str(db_path))
    db = SQLiteDatabase(db_path)
    knowledge_svc = KnowledgeService(
        settings=settings, repository=SQLiteKnowledgeRepository(db)
    )
    conv_svc = ConversationService(
        settings=settings,
        provider=provider or MockAIProvider(),
        prompt_manager=PromptManager(),
        context_manager=ContextManager(),
        knowledge_retriever=knowledge_svc.retriever,
    )
    app = create_app()
    app.dependency_overrides[get_current_user] = make_test_owner
    app.dependency_overrides[get_knowledge_service] = lambda: knowledge_svc
    app.dependency_overrides[get_conversation_service] = lambda: conv_svc
    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.anyio
async def test_sarvam_unavailable_timeout_and_invalid_payload() -> None:
    cfg = SarvamConfig(
        api_key="mock-key",
        webhook_secret="",
        max_retries=1,
        backoff_base_seconds=0.005,
    )

    def connect_err(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused")

    unavail = SarvamHttpClient(cfg, transport=httpx.MockTransport(connect_err))
    with pytest.raises(SarvamClientError, match="failed to connect"):
        await unavail.get_interaction_transcript("o", "w", "a", "i")

    def timeout_err(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out")

    to_client = SarvamHttpClient(cfg, transport=httpx.MockTransport(timeout_err))
    with pytest.raises(SarvamTimeoutError):
        await to_client.get_interaction_transcript("o", "w", "a", "i")

    def bad_json(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not-json")

    bad_client = SarvamHttpClient(cfg, transport=httpx.MockTransport(bad_json))
    with pytest.raises(SarvamInvalidResponseError):
        await bad_client.get_interaction_transcript("o", "w", "a", "i")


def test_malformed_webhook_and_invalid_prompt_config(tmp_path: Path) -> None:
    with _stage3_client(tmp_path) as client:
        bad_wh = client.post(
            "/api/v1/integrations/sarvam/webhooks/on-start",
            content=b"{not-valid-json",
            headers={"Content-Type": "application/json"},
        )
        assert bad_wh.status_code == 422
        assert bad_wh.json()["error"]["code"] == "VALIDATION_ERROR"

        bad_prompt = client.put(
            "/api/v1/diya/prompts",
            json={
                "identity": "   ",
                "business_info": "Valid",
                "communication_rules": "Valid",
                "language_instructions": "Valid",
                "response_tone": "Valid",
                "safety_instructions": "Valid",
            },
        )
        assert bad_prompt.status_code == 422
        assert bad_prompt.json()["error"]["code"] == "VALIDATION_ERROR"


def test_empty_ai_response_and_database_unavailable_fail_safely(tmp_path: Path) -> None:
    class EmptyProvider(AIProvider):
        provider_name = "empty"

        async def generate_response(self, system_instructions: str, messages: list[ProviderMessage]) -> ProviderResponse:
            return ProviderResponse(content="", provider=self.provider_name)

    with _stage3_client(tmp_path, provider=EmptyProvider()) as client:
        resp = client.post("/api/v1/diya/chat", json={"session_id": "s1", "message": "Hi"})
        assert resp.status_code == 502
        assert resp.json()["error"]["code"] == "INVALID_AI_RESPONSE"

    class BrokenKnowledgeService:
        def list_documents(self):
            raise sqlite3.OperationalError("database is locked at C:\\secret\\path.db")

    app = create_app()
    app.dependency_overrides[get_current_user] = make_test_owner
    app.dependency_overrides[get_knowledge_service] = lambda: BrokenKnowledgeService()
    with TestClient(app, raise_server_exceptions=False) as broken_client:
        db_err = broken_client.get("/api/v1/knowledge/documents")
        assert db_err.status_code == 500
        assert db_err.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
        assert "C:\\secret\\path.db" not in db_err.text
        assert "Traceback" not in db_err.text


@pytest.mark.anyio
async def test_concurrent_sessions_isolation() -> None:
    ctx = ContextManager(max_history_messages=10)
    engine = ConversationEngine(
        provider=MockAIProvider(),
        prompt_manager=PromptManager(),
        context_manager=ctx,
    )

    async def run_session(idx: int) -> None:
        sid = f"conc-{idx}"
        await engine.process_message(sid, f"Secret token USER_{idx}")

    await asyncio.gather(*(run_session(i) for i in range(10)))

    for i in range(10):
        hist = ctx.get_history(f"conc-{i}")
        assert len(hist) == 2
        assert f"USER_{i}" in hist[0].content
        for j in range(10):
            if i != j:
                assert f"USER_{j}" not in hist[0].content


def test_retrieval_benchmark_recall_precision_mrr(tmp_path: Path) -> None:
    settings = Settings(sqlite_db_path=str(tmp_path / "bench.db"))
    db = SQLiteDatabase(settings.sqlite_db_path)
    svc = KnowledgeService(settings=settings, repository=SQLiteKnowledgeRepository(db))

    docs = [
        ("What are support hours?", "Support operates Monday to Friday 9 AM to 6 PM IST.", "support"),
        ("What is the Enterprise SLA?", "Enterprise SLA guarantees 99.9% monthly uptime.", "sla"),
        ("How do refunds work?", "Annual plans include a 14-day full refund window.", "billing"),
        ("Where is the headquarters?", "Our headquarters is located in Bengaluru, India.", "company"),
        ("What languages are supported?", "Diya supports English, Hindi, and Tamil voice calls.", "features"),
    ]
    faq_ids = {}
    for q, a, cat in docs:
        faq = svc.create_faq(question=q, answer=a, category=cat)
        faq_ids[cat] = faq.document_id

    queries = [
        ("support hours", faq_ids["support"]),
        ("Enterprise SLA uptime", faq_ids["sla"]),
        ("refund window annual", faq_ids["billing"]),
        ("headquarters Bengaluru", faq_ids["company"]),
        ("languages Hindi Tamil", faq_ids["features"]),
    ]

    hits_at_3 = 0
    mrr_total = 0.0
    t0 = time.perf_counter()
    for query, expected_doc_id in queries:
        results = svc.search(query=query, top_k=3, mode="hybrid")
        doc_ids = [r.document_id for r in results]
        if expected_doc_id in doc_ids:
            hits_at_3 += 1
            rank = doc_ids.index(expected_doc_id) + 1
            mrr_total += 1.0 / rank
    elapsed_ms = (time.perf_counter() - t0) * 1000

    recall_at_3 = hits_at_3 / len(queries)
    mrr = mrr_total / len(queries)
    assert recall_at_3 == 1.0
    assert mrr >= 0.9
    assert elapsed_ms < 500.0
