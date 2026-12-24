"""Tests for Stage 1 Local SQLite persistence layer and restart durability."""

from pathlib import Path

from app.ai.context_manager import ContextManager
from app.ai.prompt_manager import DEFAULT_PROMPT_CONFIG, PromptConfig, PromptManager
from app.core.config import Settings
from app.repositories.sqlite_db import SQLiteDatabase
from app.repositories.sqlite_repositories import (
    SQLiteEvaluationRepository,
    SQLiteKnowledgeRepository,
    SQLitePromptRepository,
    SQLiteSessionRepository,
    SQLiteSettingsRepository,
)
from app.services.evaluation_service import EvaluationService
from app.services.knowledge_service import KnowledgeService


def test_sqlite_schema_tables_created(tmp_path: Path) -> None:
    db = SQLiteDatabase(tmp_path / "diya_test.db")
    with db.connection() as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    table_names = {r["name"] for r in rows}

    expected = {
        "admin_accounts",
        "admin_sessions",
        "audit_logs",
        "knowledge_documents",
        "knowledge_chunks",
        "faqs",
        "prompt_versions",
        "conversation_messages",
        "evaluation_datasets",
        "evaluation_runs",
        "unanswered_questions",
        "app_settings",
    }
    assert expected.issubset(table_names)


def test_sqlite_knowledge_and_cascade_delete(tmp_path: Path) -> None:
    db_file = tmp_path / "diya_test.db"
    settings = Settings(sqlite_db_path=str(db_file))

    db1 = SQLiteDatabase(db_file)
    svc1 = KnowledgeService(settings=settings, repository=SQLiteKnowledgeRepository(db1))
    doc, chunk_count = svc1.ingest_file(
        filename="policy.txt",
        file_bytes=b"SQLite persistence test document for Diya AI 2.0.",
        category="policy",
    )
    assert chunk_count >= 1

    # Simulate backend restart with fresh SQLiteDatabase instance
    db2 = SQLiteDatabase(db_file)
    svc2 = KnowledgeService(settings=settings, repository=SQLiteKnowledgeRepository(db2))
    assert len(svc2.list_documents()) == 1
    assert svc2.count_document_chunks(doc.document_id) == chunk_count

    # Cascade delete removes document AND its chunks
    svc2.delete_document(doc.document_id)
    assert svc2.list_documents() == []
    assert svc2.repository.list_chunks() == []


def test_sqlite_prompt_versions_sessions_eval_and_settings_persist(tmp_path: Path) -> None:
    db_file = tmp_path / "diya_test.db"

    # 1. Prompt versions
    db1 = SQLiteDatabase(db_file)
    prompt_repo1 = SQLitePromptRepository(db1)
    pm1 = PromptManager(prompt_repo=prompt_repo1)
    pm1.update_config(
        PromptConfig(
            identity="Updated Diya Identity",
            business_info=DEFAULT_PROMPT_CONFIG.business_info,
            communication_rules=DEFAULT_PROMPT_CONFIG.communication_rules,
            language_instructions=DEFAULT_PROMPT_CONFIG.language_instructions,
            response_tone="Concise",
            safety_instructions=DEFAULT_PROMPT_CONFIG.safety_instructions,
        )
    )

    # 2. Conversation session persistence + windowing
    cm1 = ContextManager(
        max_history_messages=2,
        session_repo=SQLiteSessionRepository(db1),
    )
    cm1.append_turn("sess-sqlite-1", "First Q", "First A")
    cm1.append_turn("sess-sqlite-1", "Second Q", "Second A")

    # 3. Settings persistence
    settings_repo1 = SQLiteSettingsRepository(db1)
    settings_repo1.set_setting("maintenance_mode", False)

    # 4. Evaluation unanswered persistence
    eval_repo1 = SQLiteEvaluationRepository(db1)
    eval_svc1 = EvaluationService(
        settings=Settings(sqlite_db_path=str(db_file)),
        repository=eval_repo1,  # type: ignore[arg-type]
        knowledge_service=KnowledgeService(repository=SQLiteKnowledgeRepository(db1)),
        prompt_manager=pm1,
    )
    eval_svc1.record_unanswered("Unanswered SQLite Q?", "sess-sqlite-1")

    # Simulate restart with fresh DB connection
    db2 = SQLiteDatabase(db_file)
    prompt_repo2 = SQLitePromptRepository(db2)
    pm2 = PromptManager(prompt_repo=prompt_repo2)
    assert pm2.get_config().identity == "Updated Diya Identity"
    assert len(prompt_repo2.list_versions()) == 2

    cm2 = ContextManager(
        max_history_messages=2,
        session_repo=SQLiteSessionRepository(db2),
    )
    history = cm2.get_history("sess-sqlite-1")
    assert len(history) == 2
    assert history[0].content == "Second Q"
    assert cm2.reset_session("sess-sqlite-1") is True
    assert cm2.session_exists("sess-sqlite-1") is False

    assert SQLiteSettingsRepository(db2).get_setting("maintenance_mode") is False
    assert len(SQLiteEvaluationRepository(db2).list_unanswered()) == 1
