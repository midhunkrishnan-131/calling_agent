"""SQLite repository implementations behind clean domain interfaces."""

import json
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.ai.context_manager import ContextEntry
from app.ai.prompt_manager import DEFAULT_PROMPT_CONFIG, PromptConfig
from app.evaluation.dataset import build_default_dataset
from app.evaluation.models import (
    CaseEvaluationResult,
    CaseMetricScores,
    EvaluationDataset,
    EvaluationRun,
    EvaluationRunSummary,
    EvaluationTestCase,
    UnansweredQuestion,
)
from app.knowledge.models import (
    DocumentVersion,
    FAQEntry,
    KnowledgeChunk,
    KnowledgeDocument,
)
from app.repositories.knowledge_store import KnowledgeRepository
from app.repositories.sqlite_db import SQLiteDatabase


class SQLiteKnowledgeRepository(KnowledgeRepository):
    """SQLite-backed KnowledgeRepository persisting documents, chunks, and FAQs."""

    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db

    def save_document(
        self, document: KnowledgeDocument, chunks: List[KnowledgeChunk]
    ) -> None:
        version_hist = [
            {
                "version": v.version,
                "content_hash": v.content_hash,
                "updated_at": v.updated_at.isoformat(),
                "note": v.note,
            }
            for v in document.version_history
        ]
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO knowledge_documents (
                    document_id, title, source_name, source_type, content,
                    content_hash, file_size_bytes, category, tags_json,
                    is_published, version, version_history_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(document_id) DO UPDATE SET
                    title=excluded.title,
                    source_name=excluded.source_name,
                    source_type=excluded.source_type,
                    content=excluded.content,
                    content_hash=excluded.content_hash,
                    file_size_bytes=excluded.file_size_bytes,
                    category=excluded.category,
                    tags_json=excluded.tags_json,
                    is_published=excluded.is_published,
                    version=excluded.version,
                    version_history_json=excluded.version_history_json,
                    updated_at=excluded.updated_at
                """,
                (
                    document.document_id,
                    document.title,
                    document.source_name,
                    document.source_type,
                    document.content,
                    document.content_hash,
                    document.file_size_bytes,
                    document.category,
                    json.dumps(document.tags),
                    1 if document.is_published else 0,
                    document.version,
                    json.dumps(version_hist),
                    document.created_at.isoformat(),
                    document.updated_at.isoformat(),
                ),
            )
            conn.execute(
                "DELETE FROM knowledge_chunks WHERE document_id = ?",
                (document.document_id,),
            )
            for chunk in chunks:
                conn.execute(
                    """
                    INSERT INTO knowledge_chunks (
                        chunk_id, document_id, chunk_index, content, metadata_json, embedding_json
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chunk.chunk_id,
                        chunk.document_id,
                        chunk.chunk_index,
                        chunk.content,
                        json.dumps(chunk.metadata),
                        json.dumps(chunk.embedding),
                    ),
                )

    def _row_to_doc(self, row: Any) -> KnowledgeDocument:
        versions = [
            DocumentVersion(
                version=v["version"],
                content_hash=v["content_hash"],
                updated_at=datetime.fromisoformat(v["updated_at"]),
                note=v.get("note", ""),
            )
            for v in json.loads(row["version_history_json"])
        ]
        return KnowledgeDocument(
            document_id=row["document_id"],
            title=row["title"],
            source_name=row["source_name"],
            source_type=row["source_type"],
            content=row["content"],
            content_hash=row["content_hash"],
            file_size_bytes=row["file_size_bytes"],
            category=row["category"],
            tags=json.loads(row["tags_json"]),
            is_published=bool(row["is_published"]),
            version=row["version"],
            version_history=versions,
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def get_document(self, document_id: str) -> Optional[KnowledgeDocument]:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM knowledge_documents WHERE document_id = ?",
                (document_id,),
            ).fetchone()
        return self._row_to_doc(row) if row else None

    def find_document_by_hash(self, content_hash: str) -> Optional[KnowledgeDocument]:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM knowledge_documents WHERE content_hash = ?",
                (content_hash,),
            ).fetchone()
        return self._row_to_doc(row) if row else None

    def list_documents(self) -> List[KnowledgeDocument]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM knowledge_documents ORDER BY updated_at DESC"
            ).fetchall()
        return [self._row_to_doc(r) for r in rows]

    def delete_document(self, document_id: str) -> bool:
        with self._db.connection() as conn:
            cur = conn.execute(
                "DELETE FROM knowledge_documents WHERE document_id = ?",
                (document_id,),
            )
        return cur.rowcount > 0

    def list_chunks(self) -> List[KnowledgeChunk]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM knowledge_chunks ORDER BY document_id, chunk_index"
            ).fetchall()
        return [
            KnowledgeChunk(
                chunk_id=r["chunk_id"],
                document_id=r["document_id"],
                chunk_index=r["chunk_index"],
                content=r["content"],
                metadata=json.loads(r["metadata_json"]),
                embedding=json.loads(r["embedding_json"]),
            )
            for r in rows
        ]

    def save_faq(self, faq: FAQEntry) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO faqs (
                    faq_id, question, answer, category, tags_json,
                    is_published, version, document_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(faq_id) DO UPDATE SET
                    question=excluded.question,
                    answer=excluded.answer,
                    category=excluded.category,
                    tags_json=excluded.tags_json,
                    is_published=excluded.is_published,
                    version=excluded.version,
                    document_id=excluded.document_id,
                    updated_at=excluded.updated_at
                """,
                (
                    faq.faq_id,
                    faq.question,
                    faq.answer,
                    faq.category,
                    json.dumps(faq.tags),
                    1 if faq.is_published else 0,
                    faq.version,
                    faq.document_id,
                    faq.created_at.isoformat(),
                    faq.updated_at.isoformat(),
                ),
            )

    def _row_to_faq(self, row: Any) -> FAQEntry:
        return FAQEntry(
            faq_id=row["faq_id"],
            question=row["question"],
            answer=row["answer"],
            category=row["category"],
            tags=json.loads(row["tags_json"]),
            is_published=bool(row["is_published"]),
            version=row["version"],
            document_id=row["document_id"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def list_faqs(self) -> List[FAQEntry]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM faqs ORDER BY updated_at DESC"
            ).fetchall()
        return [self._row_to_faq(r) for r in rows]

    def get_faq(self, faq_id: str) -> Optional[FAQEntry]:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM faqs WHERE faq_id = ?", (faq_id,)
            ).fetchone()
        return self._row_to_faq(row) if row else None

    def delete_faq(self, faq_id: str) -> bool:
        with self._db.connection() as conn:
            cur = conn.execute("DELETE FROM faqs WHERE faq_id = ?", (faq_id,))
        return cur.rowcount > 0


class SQLitePromptRepository:
    """SQLite-backed versioned prompt storage."""

    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db
        if self.get_active_prompt() is None:
            self.save_prompt(DEFAULT_PROMPT_CONFIG, note="Initial default prompt")

    def get_active_prompt(self) -> Optional[PromptConfig]:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM prompt_versions WHERE is_active = 1 ORDER BY version_id DESC LIMIT 1"
            ).fetchone()
        if not row:
            return None
        return PromptConfig(
            identity=row["identity"],
            business_info=row["business_info"],
            communication_rules=row["communication_rules"],
            language_instructions=row["language_instructions"],
            response_tone=row["response_tone"],
            safety_instructions=row["safety_instructions"],
        )

    def save_prompt(self, config: PromptConfig, note: str = "Updated prompt") -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._db.connection() as conn:
            conn.execute("UPDATE prompt_versions SET is_active = 0 WHERE is_active = 1")
            cur = conn.execute(
                """
                INSERT INTO prompt_versions (
                    identity, business_info, communication_rules,
                    language_instructions, response_tone, safety_instructions,
                    note, is_active, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    config.identity,
                    config.business_info,
                    config.communication_rules,
                    config.language_instructions,
                    config.response_tone,
                    config.safety_instructions,
                    note,
                    now,
                ),
            )
            return int(cur.lastrowid or 0)

    def list_versions(self) -> List[Dict[str, Any]]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT version_id, note, is_active, created_at FROM prompt_versions ORDER BY version_id DESC"
            ).fetchall()
        return [dict(r) for r in rows]


class SQLiteSessionRepository:
    """SQLite-backed conversation session history repository."""

    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db

    def get_messages(self, session_id: str) -> List[ContextEntry]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT role, content, timestamp FROM conversation_messages WHERE session_id = ? ORDER BY message_id ASC",
                (session_id,),
            ).fetchall()
        return [
            ContextEntry(
                role=r["role"],
                content=r["content"],
                timestamp=datetime.fromisoformat(r["timestamp"]),
            )
            for r in rows
        ]

    def append_turn(
        self,
        session_id: str,
        user_entry: ContextEntry,
        assistant_entry: ContextEntry,
        max_history_messages: int,
    ) -> None:
        with self._db.connection() as conn:
            conn.execute(
                "INSERT INTO conversation_messages (session_id, role, content, timestamp) VALUES (?, ?, ?, ?)",
                (session_id, user_entry.role, user_entry.content, user_entry.timestamp.isoformat()),
            )
            conn.execute(
                "INSERT INTO conversation_messages (session_id, role, content, timestamp) VALUES (?, ?, ?, ?)",
                (
                    session_id,
                    assistant_entry.role,
                    assistant_entry.content,
                    assistant_entry.timestamp.isoformat(),
                ),
            )
            # Trim oldest messages beyond max_history_messages
            conn.execute(
                """
                DELETE FROM conversation_messages
                WHERE session_id = ?
                  AND message_id NOT IN (
                      SELECT message_id FROM conversation_messages
                      WHERE session_id = ?
                      ORDER BY message_id DESC
                      LIMIT ?
                  )
                """,
                (session_id, session_id, max_history_messages),
            )

    def reset_session(self, session_id: str) -> bool:
        with self._db.connection() as conn:
            cur = conn.execute(
                "DELETE FROM conversation_messages WHERE session_id = ?",
                (session_id,),
            )
        return cur.rowcount > 0

    def session_exists(self, session_id: str) -> bool:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM conversation_messages WHERE session_id = ? LIMIT 1",
                (session_id,),
            ).fetchone()
        return row is not None


class SQLiteEvaluationRepository:
    """SQLite-backed repository for evaluation datasets, runs, and unanswered questions."""

    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db
        if not self.list_datasets():
            self.save_dataset(build_default_dataset())

    def save_dataset(self, dataset: EvaluationDataset) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO evaluation_datasets (dataset_id, name, description, test_cases_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(dataset_id) DO UPDATE SET
                    name=excluded.name,
                    description=excluded.description,
                    test_cases_json=excluded.test_cases_json
                """,
                (
                    dataset.dataset_id,
                    dataset.name,
                    dataset.description,
                    json.dumps([asdict(c) for c in dataset.test_cases]),
                    dataset.created_at.isoformat(),
                ),
            )

    def _row_to_dataset(self, row: Any) -> EvaluationDataset:
        cases = [
            EvaluationTestCase(**c) for c in json.loads(row["test_cases_json"])
        ]
        return EvaluationDataset(
            dataset_id=row["dataset_id"],
            name=row["name"],
            description=row["description"],
            test_cases=cases,
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def get_dataset(self, dataset_id: str) -> Optional[EvaluationDataset]:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM evaluation_datasets WHERE dataset_id = ?", (dataset_id,)
            ).fetchone()
        return self._row_to_dataset(row) if row else None

    def list_datasets(self) -> List[EvaluationDataset]:
        with self._db.connection() as conn:
            rows = conn.execute("SELECT * FROM evaluation_datasets").fetchall()
        return [self._row_to_dataset(r) for r in rows]

    def save_run(self, run: EvaluationRun) -> None:
        results_payload = [
            {
                "test_id": c.test_id,
                "category": c.category,
                "user_question": c.user_question,
                "expected_behavior": c.expected_behavior,
                "actual_response": c.actual_response,
                "passed": c.passed,
                "grounded": c.grounded,
                "retrieved_sources": c.retrieved_sources,
                "metrics": asdict(c.metrics),
                "failure_reason": c.failure_reason,
            }
            for c in run.results
        ]
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO evaluation_runs (run_id, dataset_id, dataset_name, provider, summary_json, results_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.run_id,
                    run.dataset_id,
                    run.dataset_name,
                    run.provider,
                    json.dumps(asdict(run.summary)),
                    json.dumps(results_payload),
                    run.created_at.isoformat(),
                ),
            )

    def _row_to_run(self, row: Any) -> EvaluationRun:
        s = json.loads(row["summary_json"])
        results = [
            CaseEvaluationResult(
                test_id=r["test_id"],
                category=r["category"],
                user_question=r["user_question"],
                expected_behavior=r["expected_behavior"],
                actual_response=r["actual_response"],
                passed=r["passed"],
                grounded=r["grounded"],
                retrieved_sources=r.get("retrieved_sources", []),
                metrics=CaseMetricScores(**r["metrics"]),
                failure_reason=r.get("failure_reason", ""),
            )
            for r in json.loads(row["results_json"])
        ]
        return EvaluationRun(
            run_id=row["run_id"],
            dataset_id=row["dataset_id"],
            dataset_name=row["dataset_name"],
            provider=row["provider"],
            summary=EvaluationRunSummary(**s),
            results=results,
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def get_run(self, run_id: str) -> Optional[EvaluationRun]:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM evaluation_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
        return self._row_to_run(row) if row else None

    def list_runs(self) -> List[EvaluationRun]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM evaluation_runs ORDER BY created_at DESC"
            ).fetchall()
        return [self._row_to_run(r) for r in rows]

    def save_unanswered(self, item: UnansweredQuestion) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO unanswered_questions (
                    question_id, question, session_id, timestamp,
                    retrieved_sources_json, reason_for_fallback, status, converted_faq_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(question_id) DO UPDATE SET
                    status=excluded.status,
                    converted_faq_id=excluded.converted_faq_id
                """,
                (
                    item.question_id,
                    item.question,
                    item.session_id,
                    item.timestamp.isoformat(),
                    json.dumps(item.retrieved_sources),
                    item.reason_for_fallback,
                    item.status,
                    item.converted_faq_id,
                ),
            )

    def _row_to_unanswered(self, row: Any) -> UnansweredQuestion:
        return UnansweredQuestion(
            question_id=row["question_id"],
            question=row["question"],
            session_id=row["session_id"],
            timestamp=datetime.fromisoformat(row["timestamp"]),
            retrieved_sources=json.loads(row["retrieved_sources_json"]),
            reason_for_fallback=row["reason_for_fallback"],
            status=row["status"],
            converted_faq_id=row["converted_faq_id"],
        )

    def get_unanswered(self, question_id: str) -> Optional[UnansweredQuestion]:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM unanswered_questions WHERE question_id = ?", (question_id,)
            ).fetchone()
        return self._row_to_unanswered(row) if row else None

    def list_unanswered(self) -> List[UnansweredQuestion]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM unanswered_questions ORDER BY timestamp DESC"
            ).fetchall()
        return [self._row_to_unanswered(r) for r in rows]


class SQLiteSettingsRepository:
    """SQLite-backed key/value application settings store."""

    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db

    def set_setting(self, key: str, value: Any) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO app_settings (setting_key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(setting_key) DO UPDATE SET
                    value_json=excluded.value_json,
                    updated_at=excluded.updated_at
                """,
                (key, json.dumps(value), now),
            )

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT value_json FROM app_settings WHERE setting_key = ?", (key,)
            ).fetchone()
        return json.loads(row["value_json"]) if row else default
