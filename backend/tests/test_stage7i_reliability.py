"""Stage 7I: Reliability Engineering, Backup/Restore, DB Recovery & Resource Monitoring tests."""

import asyncio
import sqlite3
import time
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.context_manager import ContextManager
from app.ai.engine import ConversationEngine
from app.ai.mock_provider import MockAIProvider
from app.ai.prompt_manager import PromptManager
from app.ai.provider_interface import AIProviderError, AIProviderTimeoutError
from app.ai.sarvam_chat_provider import SarvamChatProvider
from app.auth.rbac import get_current_user
from app.core.config import Settings, get_settings
from app.main import create_app
from app.monitoring import APIMetricsCollector, SystemResourceMonitor
from app.repositories.backup import (
    BackupError,
    create_timestamped_backup,
    restore_sqlite_backup,
    verify_sqlite_integrity,
)
from app.repositories.sqlite_db import SQLiteDatabase
from app.repositories.sqlite_repositories import (
    SQLiteKnowledgeRepository,
    SQLitePromptRepository,
    SQLiteSessionRepository,
)
from app.services.knowledge_service import KnowledgeService
from tests.conftest import make_test_owner


def test_7i_resource_monitoring_windows_rss_and_explicit_unavailable(tmp_path: Path) -> None:
    db_path = tmp_path / "res.db"
    SQLiteDatabase(db_path)
    snap = SystemResourceMonitor(startup_ms=15.0).snapshot(str(db_path))
    assert snap["process_memory_status"] == "ok"
    assert snap["process_memory_mb"] is not None and snap["process_memory_mb"] > 0.0
    assert snap["available_memory_status"] == "ok"
    assert snap["available_system_memory_mb"] is not None and snap["available_system_memory_mb"] > 0.0
    assert snap["sqlite_ok"] is True

    # Explicit unavailable state (never silent 0.0)
    with patch("app.monitoring.system_metrics._get_process_memory_mb", return_value=(None, "unsupported_platform")):
        snap_unavail = SystemResourceMonitor().snapshot(str(db_path))
        assert snap_unavail["process_memory_mb"] is None
        assert snap_unavail["process_memory_status"] == "unsupported_platform"


def test_7i_backup_and_restore_into_separate_location(tmp_path: Path) -> None:
    src_db = tmp_path / "primary.db"
    db = SQLiteDatabase(src_db)
    kb = KnowledgeService(settings=Settings(sqlite_db_path=str(src_db)), repository=SQLiteKnowledgeRepository(db))
    doc, _ = kb.ingest_file("backup_test.txt", b"Backup verification document content.", title="Backup Doc")

    bak = create_timestamped_backup(src_db, tmp_path / "backups")
    assert bak.backup_path.exists()
    assert bak.integrity_ok is True
    assert bak.foreign_keys_ok is True
    assert bak.size_bytes > 0

    restored_db = tmp_path / "restored" / "restored.db"
    res = restore_sqlite_backup(bak.backup_path, restored_db)
    assert res.integrity_ok is True
    assert res.foreign_keys_ok is True

    db_restored = SQLiteDatabase(restored_db)
    assert SQLiteKnowledgeRepository(db_restored).get_document(doc.document_id) is not None

    with pytest.raises(BackupError):
        create_timestamped_backup(tmp_path / "missing.db", tmp_path / "backups")


def test_7i_sqlite_recovery_lock_rollback_fk_and_temp_unavailable(tmp_path: Path) -> None:
    db_path = tmp_path / "rec.db"
    db = SQLiteDatabase(db_path)

    # Foreign-key violation rejected
    with pytest.raises(sqlite3.IntegrityError):
        with db.connection() as conn:
            conn.execute(
                "INSERT INTO knowledge_chunks(chunk_id, document_id, chunk_index, content, metadata_json, embedding_json) VALUES ('c1', 'nonexistent-doc', 0, 'x', '{}', '[]')"
            )

    # Interrupted write / rollback leaves no partial rows
    with pytest.raises(RuntimeError):
        with db.connection() as conn:
            conn.execute(
                "INSERT INTO app_settings(setting_key, value_json, updated_at) VALUES ('partial_key', '{}', '2026-01-01')"
            )
            raise RuntimeError("Simulated crash mid-transaction")
    with db.connection() as conn:
        assert conn.execute("SELECT 1 FROM app_settings WHERE setting_key='partial_key'").fetchone() is None

    # Database lock simulation (immediate lock from another connection)
    lock_conn = sqlite3.connect(str(db_path), timeout=0.05)
    lock_conn.execute("BEGIN EXCLUSIVE")
    try:
        with pytest.raises(sqlite3.OperationalError):
            with sqlite3.connect(str(db_path), timeout=0.05) as c2:
                c2.execute("INSERT INTO app_settings(setting_key, value_json, updated_at) VALUES ('k', '{}', '2026')")
    finally:
        lock_conn.rollback()
        lock_conn.close()

    # Recovery after lock released
    int_ok, fk_ok = verify_sqlite_integrity(db_path)
    assert int_ok and fk_ok

    # Degraded readiness when DB path unavailable, then recovers when valid
    bad_settings = Settings(sqlite_db_path=str(tmp_path / "missing_dir" / "bad.db"))
    good_settings = Settings(sqlite_db_path=str(db_path))
    state = {"cfg": bad_settings}
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: state["cfg"]
    app.dependency_overrides[get_current_user] = lambda: make_test_owner()
    client = TestClient(app)

    assert client.get("/ready").json()["status"] == "degraded"
    state["cfg"] = good_settings
    r_ok = client.get("/ready")
    assert r_ok.json()["status"] == "ready"
    assert client.get("/api/v1/monitoring/summary").json()["monitoring"]["recovery"]["database_healthy"] is True


@pytest.mark.anyio
async def test_7i_provider_failure_recovery_without_restart() -> None:
    calls = {"n": 0}

    async def _flaky_handler(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ReadTimeout("timeout", request=req)
        if calls["n"] == 2:
            return httpx.Response(429, json={"error": "rate limit"})
        return httpx.Response(
            200,
            json={
                "model": "sarvam-105b-conversations",
                "choices": [{"message": {"content": "Recovered response."}}],
            },
        )

    provider = SarvamChatProvider(api_key="test-key", transport=httpx.MockTransport(_flaky_handler))
    with pytest.raises(AIProviderTimeoutError):
        await provider.generate_response("sys", [])
    with pytest.raises(AIProviderError):
        await provider.generate_response("sys", [])
    # Third call recovers cleanly without restart
    ok = await provider.generate_response("sys", [])
    assert ok.content == "Recovered response."


@pytest.mark.anyio
async def test_7i_sustained_workload_stability_and_session_persistence(tmp_path: Path) -> None:
    db_path = tmp_path / "soak.db"
    db = SQLiteDatabase(db_path)
    kb = KnowledgeService(settings=Settings(sqlite_db_path=str(db_path)), repository=SQLiteKnowledgeRepository(db))
    kb.ingest_file("soak.txt", b"Diya support hours are 9 AM to 7 PM IST.", title="Soak Doc")
    cm = ContextManager(session_repo=SQLiteSessionRepository(db))
    engine = ConversationEngine(
        provider=MockAIProvider(),
        prompt_manager=PromptManager(prompt_repo=SQLitePromptRepository(db)),
        context_manager=cm,
        knowledge_retriever=kb.retriever,
    )
    metrics = APIMetricsCollector()

    for i in range(60):
        t0 = time.perf_counter()
        res = await engine.process_message(f"soak-{i % 10}", "What are support hours?")
        metrics.record("POST", "/api/v1/diya/chat", 200, (time.perf_counter() - t0) * 1000)
        assert res.grounded is True

    snap = metrics.snapshot()
    assert snap["total_requests"] == 60
    assert snap["failed_requests"] == 0
    assert len(ContextManager(session_repo=SQLiteSessionRepository(SQLiteDatabase(db_path))).get_history("soak-0")) == 10
