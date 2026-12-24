"""Stage 7H: Observability, Structured Logging, Metrics, Alerts & Monitoring Dashboard tests."""

import asyncio
import json
import logging
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from app.ai.context_manager import ContextManager
from app.ai.engine import ConversationEngine
from app.ai.llm_observability import LLMObservabilityTracker
from app.ai.mock_provider import MockAIProvider
from app.ai.prompt_manager import PromptManager
from app.auth.rbac import get_current_user
from app.core.config import Settings
from app.core.logging import (
    StructuredFormatter,
    redact_sensitive_text,
    reset_request_context,
    set_request_context,
)
from app.main import create_app
from app.monitoring import (
    APIMetricsCollector,
    AlertEvaluator,
    AlertThresholds,
    RAGMetricsTracker,
    SystemResourceMonitor,
    VoiceMetricsTracker,
)
from app.repositories.auth_repository import AdminAccount
from app.repositories.sqlite_db import SQLiteDatabase
from app.repositories.sqlite_repositories import (
    SQLiteKnowledgeRepository,
    SQLitePromptRepository,
    SQLiteSessionRepository,
)
from app.services.knowledge_service import KnowledgeService
from tests.conftest import make_test_owner


def test_7h_structured_logging_request_id_and_redaction() -> None:
    sample = "Bearer eyJabc.123 password=MySecret99 api_key=sk-1234567890abcdef diya_session=tok999"
    redacted = redact_sensitive_text(sample)
    assert "eyJabc.123" not in redacted
    assert "MySecret99" not in redacted
    assert "sk-1234567890abcdef" not in redacted
    assert "tok999" not in redacted

    toks = set_request_context("req-test-1", "trc-test-1")
    try:
        formatter = StructuredFormatter()
        rec = logging.LogRecord(
            name="diya.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="api_key=sk-secret1234567890",
            args=(),
            exc_info=None,
        )
        parsed = json.loads(formatter.format(rec))
        assert parsed["request_id"] == "req-test-1"
        assert parsed["trace_id"] == "trc-test-1"
        assert "sk-secret1234567890" not in parsed["message"]
        assert "[REDACTED]" in parsed["message"]
    finally:
        reset_request_context(toks)


def test_7h_api_metrics_and_latency_percentiles() -> None:
    collector = APIMetricsCollector()
    for lat in [10.0, 20.0, 30.0, 40.0, 100.0]:
        collector.record("GET", "/api/v1/diya/status", 200, lat)
    collector.record("POST", "/api/v1/diya/chat", 500, 200.0)

    snap = collector.snapshot()
    assert snap["total_requests"] == 6
    assert snap["successful_requests"] == 5
    assert snap["failed_requests"] == 1
    assert snap["p50_latency_ms"] >= 20.0
    assert snap["p95_latency_ms"] >= 100.0
    assert "GET /api/v1/diya/status" in snap["endpoints"]


def test_7h_llm_mock_vs_real_classification_and_rag_voice_system_metrics(tmp_path: Path) -> None:
    llm = LLMObservabilityTracker()
    llm.record_success("mock", "mock", 5.0, used_fallback=False, ttft_ms=1.2)
    llm.record_error(is_timeout=True, provider="sarvam_chat")
    llm.record_error(is_rate_limit=True, provider="sarvam_chat")
    llm.record_error(is_auth_error=True, provider="sarvam_chat")
    snap = llm.snapshot()
    assert snap["mock_provider_metrics"]["success_count"] == 1
    assert snap["real_provider_metrics"]["failure_count"] == 3
    assert snap["real_provider_metrics"]["timeout_count"] == 1
    assert snap["real_provider_metrics"]["rate_limit_count"] == 1
    assert snap["real_provider_metrics"]["auth_error_count"] == 1

    rag = RAGMetricsTracker()
    rag.record(1.0, 2.0, 0.5, 0.5, 4.0, 2, 120, True, 0.8)
    rag_snap = rag.snapshot()
    assert rag_snap["query_count"] == 1
    assert rag_snap["avg_stage_latency_ms"]["total_ms"] == 4.0

    voice = VoiceMetricsTracker()
    voice.record_created()
    voice.record_transition("COMPLETED")
    voice.record_interruption()
    voice.record_silence()
    voice.record_turn_latencies(12.0, 0.0)
    v_snap = voice.snapshot()
    assert v_snap["simulated_only"] is True
    assert v_snap["sessions_created"] == 1
    assert v_snap["sessions_completed"] == 1

    db_path = tmp_path / "sys_mon.db"
    SQLiteDatabase(db_path)
    sys_snap = SystemResourceMonitor(startup_ms=42.0).snapshot(str(db_path))
    assert sys_snap["sqlite_ok"] is True
    assert sys_snap["sqlite_file_size_bytes"] > 0
    assert sys_snap["startup_ms"] == 42.0


def test_7h_alert_thresholds_and_monitoring_rbac() -> None:
    evaluator = AlertEvaluator(AlertThresholds(max_api_error_rate=0.10, min_requests_for_error_rate=5))
    alerts = evaluator.evaluate(
        api_metrics={"total_requests": 10, "error_rate": 0.5, "p95_latency_ms": 1500.0},
        llm_metrics={"error_count": 4},
        rag_metrics={"query_count": 5, "insufficient_evidence_rate": 0.8},
        voice_metrics={"sessions_failed": 3},
        system_metrics={"sqlite_ok": False, "process_memory_mb": 2048.0},
    )
    rules = {a["rule"] for a in alerts}
    assert {
        "high_api_error_rate",
        "high_p95_latency",
        "repeated_ai_provider_failures",
        "sqlite_unavailable",
        "high_memory_usage",
        "excessive_rag_fallback",
        "repeated_voice_failures",
    }.issubset(rules)

    app = create_app()
    c_anon = TestClient(app)
    assert c_anon.get("/api/v1/monitoring/summary").status_code == 401

    # Request ID header propagated
    r_health = c_anon.get("/health", headers={"X-Request-ID": "req-prop-7h"})
    assert r_health.headers.get("X-Request-ID") == "req-prop-7h"
    r_ready = c_anon.get("/ready")
    assert r_ready.status_code == 200
    assert "voice_simulation_available" in r_ready.json()
    assert r_ready.json()["live_inference_verified"] is False

    # Viewer gets summary with recent_errors redacted/empty
    app.dependency_overrides[get_current_user] = lambda: AdminAccount(
        account_id="v1", username="viewer", email="v@local", password_hash="x", role="viewer",
        is_active=True, created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
    )
    c_viewer = TestClient(app)
    r_view = c_viewer.get("/api/v1/monitoring/summary")
    assert r_view.status_code == 200
    assert r_view.json()["monitoring"]["recent_errors"] == []

    # Owner gets full monitoring metrics
    app.dependency_overrides[get_current_user] = lambda: make_test_owner()
    c_owner = TestClient(app)
    assert c_owner.get("/api/v1/monitoring/metrics").status_code == 200
    assert c_owner.get("/api/v1/monitoring/alerts").status_code == 200


@pytest.mark.anyio
async def test_7h_concurrency_metrics_consistency(tmp_path: Path) -> None:
    db_path = tmp_path / "conc_7h.db"
    db = SQLiteDatabase(db_path)
    kb = KnowledgeService(settings=Settings(sqlite_db_path=str(db_path)), repository=SQLiteKnowledgeRepository(db))
    kb.ingest_file("doc.txt", b"Diya support is open 9 AM to 7 PM IST.", title="Support")
    rag_metrics = RAGMetricsTracker()
    llm_obs = LLMObservabilityTracker()
    engine = ConversationEngine(
        provider=MockAIProvider(),
        prompt_manager=PromptManager(prompt_repo=SQLitePromptRepository(db)),
        context_manager=ContextManager(session_repo=SQLiteSessionRepository(db)),
        knowledge_retriever=kb.retriever,
        observability=llm_obs,
        rag_metrics=rag_metrics,
    )
    await asyncio.gather(*[engine.process_message(f"m-{i}", "What are support hours?") for i in range(10)])
    assert llm_obs.snapshot()["request_count"] == 10
    assert rag_metrics.snapshot()["query_count"] == 10


def test_7h_monitoring_dashboard_playwright(tmp_path: Path) -> None:
    owner_user = "mon_owner"
    owner_pass = "MonOwnerPass!2026"
    env = os.environ.copy()
    env["SQLITE_DB_PATH"] = str(tmp_path / "mon_pw.db")
    env["LOCAL_OWNER_BOOTSTRAP_USERNAME"] = owner_user
    env["LOCAL_OWNER_BOOTSTRAP_EMAIL"] = "mon@local.dev"
    env["LOCAL_OWNER_BOOTSTRAP_PASSWORD"] = owner_pass

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8018"],
        cwd=str(Path(__file__).resolve().parent.parent),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        base_url = "http://127.0.0.1:8018"
        for _ in range(40):
            try:
                if httpx.get(f"{base_url}/health", timeout=2.0).status_code == 200:
                    break
            except Exception:
                time.sleep(0.25)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1366, "height": 768})
            page.goto(f"{base_url}/dashboard/", wait_until="networkidle")
            page.fill("#loginUsername", owner_user)
            page.fill("#loginPassword", owner_pass)
            page.click("#loginSubmitBtn")
            page.wait_for_selector(f"#userRoleBadge:has-text('{owner_user}')")

            page.click("button.nav-btn[data-page='monitoring']")
            page.wait_for_selector("#monProviderBadge:has-text('mock_available')")
            page.wait_for_selector("#monApiReqs:not(:has-text('-'))")
            browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)
