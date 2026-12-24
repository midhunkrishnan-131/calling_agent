"""Supabase implementations of the repository contracts used with SQLite.

Column names match SQLite, so rows are turned back into models by the same
converters the SQLite repositories use.
"""

import json
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.ai.context_manager import ContextEntry
from app.ai.prompt_manager import DEFAULT_PROMPT_CONFIG, PromptConfig
from app.evaluation.dataset import build_default_dataset
from app.evaluation.models import EvaluationDataset, EvaluationRun, UnansweredQuestion
from app.knowledge.models import FAQEntry, KnowledgeChunk, KnowledgeDocument
from app.repositories.auth_repository import (
    AdminAccount,
    AdminSession,
    AuditLogEntry,
    SQLiteAuthRepository,
)
from app.repositories.call_repository import CallRecord
from app.repositories.knowledge_store import KnowledgeRepository
from app.repositories.sqlite_repositories import (
    SQLiteEvaluationRepository,
    SQLiteKnowledgeRepository,
)
from app.repositories.supabase_client import SupabaseClient, SupabaseError
from app.voice.models import VoiceEventRecord, VoiceSessionRecord
from app.voice.repository import CallStateRepository, SQLiteCallStateRepository


def _as_sqlite_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """SQLite stores *_json columns as text; PostgREST returns them decoded."""
    return {k: json.dumps(v) if k.endswith("_json") else v for k, v in row.items()}


def _iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value else None


class SupabaseKnowledgeRepository(KnowledgeRepository):
    _row_to_doc = SQLiteKnowledgeRepository._row_to_doc
    _row_to_faq = SQLiteKnowledgeRepository._row_to_faq

    def __init__(self, client: SupabaseClient) -> None:
        self._client = client

    def save_document(self, document: KnowledgeDocument, chunks: List[KnowledgeChunk]) -> None:
        record = {
            "document_id": document.document_id,
            "title": document.title,
            "source_name": document.source_name,
            "source_type": document.source_type,
            "content": document.content,
            "content_hash": document.content_hash,
            "file_size_bytes": document.file_size_bytes,
            "category": document.category,
            "tags_json": document.tags,
            "is_published": document.is_published,
            "version": document.version,
            "version_history_json": [
                {
                    "version": v.version,
                    "content_hash": v.content_hash,
                    "updated_at": v.updated_at.isoformat(),
                    "note": v.note,
                }
                for v in document.version_history
            ],
            "created_at": _iso(document.created_at),
            "updated_at": _iso(document.updated_at),
        }
        chunk_records = [
            {
                "chunk_id": c.chunk_id,
                "document_id": c.document_id,
                "chunk_index": c.chunk_index,
                "content": c.content,
                "metadata_json": c.metadata,
                "embedding_json": c.embedding,
            }
            for c in chunks
        ]
        self._client.rpc("save_knowledge_document", {"p_document": record, "p_chunks": chunk_records})

    def _document(self, filters: Dict[str, Any]) -> Optional[KnowledgeDocument]:
        row = self._client.select_one("knowledge_documents", filters)
        return self._row_to_doc(_as_sqlite_row(row)) if row else None

    def get_document(self, document_id: str) -> Optional[KnowledgeDocument]:
        return self._document({"document_id": document_id})

    def find_document_by_hash(self, content_hash: str) -> Optional[KnowledgeDocument]:
        return self._document({"content_hash": content_hash})

    def list_documents(self) -> List[KnowledgeDocument]:
        rows = self._client.select("knowledge_documents", order="updated_at.desc,document_id")
        return [self._row_to_doc(_as_sqlite_row(r)) for r in rows]

    def delete_document(self, document_id: str) -> bool:
        return self._client.delete("knowledge_documents", {"document_id": document_id}) > 0

    def list_chunks(self) -> List[KnowledgeChunk]:
        rows = self._client.select("knowledge_chunks", order="document_id,chunk_index,chunk_id")
        return [
            KnowledgeChunk(
                chunk_id=r["chunk_id"],
                document_id=r["document_id"],
                chunk_index=r["chunk_index"],
                content=r["content"],
                metadata=r["metadata_json"],
                embedding=r["embedding_json"],
            )
            for r in rows
        ]

    def save_faq(self, faq: FAQEntry) -> None:
        record = {
            "faq_id": faq.faq_id,
            "question": faq.question,
            "answer": faq.answer,
            "category": faq.category,
            "tags_json": faq.tags,
            "is_published": faq.is_published,
            "version": faq.version,
            "document_id": faq.document_id,
            "created_at": _iso(faq.created_at),
            "updated_at": _iso(faq.updated_at),
        }
        self._client.insert("faqs", record, on_conflict="faq_id", resolution="merge-duplicates")

    def list_faqs(self) -> List[FAQEntry]:
        rows = self._client.select("faqs", order="updated_at.desc,faq_id")
        return [self._row_to_faq(_as_sqlite_row(r)) for r in rows]

    def get_faq(self, faq_id: str) -> Optional[FAQEntry]:
        row = self._client.select_one("faqs", {"faq_id": faq_id})
        return self._row_to_faq(_as_sqlite_row(row)) if row else None

    def delete_faq(self, faq_id: str) -> bool:
        return self._client.delete("faqs", {"faq_id": faq_id}) > 0


class SupabasePromptRepository:
    def __init__(self, client: SupabaseClient) -> None:
        self._client = client
        if self.get_active_prompt() is None:
            self.save_prompt(DEFAULT_PROMPT_CONFIG, note="Initial default prompt")

    def get_active_prompt(self) -> Optional[PromptConfig]:
        row = self._client.select_one("prompt_versions", {"is_active": True}, order="version_id.desc")
        if not row:
            return None
        return PromptConfig(**{name: row[name] for name in asdict(DEFAULT_PROMPT_CONFIG)})

    def save_prompt(self, config: PromptConfig, note: str = "Updated prompt") -> int:
        record = {**asdict(config), "note": note, "created_at": datetime.now(timezone.utc).isoformat()}
        return int(self._client.rpc("save_prompt", {"p_prompt": record}))

    def list_versions(self) -> List[Dict[str, Any]]:
        rows = self._client.select(
            "prompt_versions", order="version_id.desc", columns="version_id,note,is_active,created_at"
        )
        # SQLite returns is_active as 0/1 and the API exposes it unchanged.
        return [{**r, "is_active": int(r["is_active"])} for r in rows]


class SupabaseSessionRepository:
    def __init__(self, client: SupabaseClient) -> None:
        self._client = client

    def get_messages(self, session_id: str) -> List[ContextEntry]:
        rows = self._client.select(
            "conversation_messages", {"session_id": session_id}, order="message_id"
        )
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
        entries = [
            {"role": e.role, "content": e.content, "timestamp": e.timestamp.isoformat()}
            for e in (user_entry, assistant_entry)
        ]
        self._client.rpc(
            "append_turn",
            {"p_session_id": session_id, "p_entries": entries, "p_max_messages": max_history_messages},
        )

    def reset_session(self, session_id: str) -> bool:
        return self._client.delete("conversation_messages", {"session_id": session_id}) > 0

    def session_exists(self, session_id: str) -> bool:
        return self._client.select_one("conversation_messages", {"session_id": session_id}) is not None


class SupabaseEvaluationRepository:
    _row_to_dataset = SQLiteEvaluationRepository._row_to_dataset
    _row_to_run = SQLiteEvaluationRepository._row_to_run
    _row_to_unanswered = SQLiteEvaluationRepository._row_to_unanswered

    def __init__(self, client: SupabaseClient) -> None:
        self._client = client
        if not self.list_datasets():
            self.save_dataset(build_default_dataset())

    def save_dataset(self, dataset: EvaluationDataset) -> None:
        record = {
            "dataset_id": dataset.dataset_id,
            "name": dataset.name,
            "description": dataset.description,
            "test_cases_json": [asdict(c) for c in dataset.test_cases],
            "created_at": _iso(dataset.created_at),
        }
        self._client.insert(
            "evaluation_datasets", record, on_conflict="dataset_id", resolution="merge-duplicates"
        )

    def get_dataset(self, dataset_id: str) -> Optional[EvaluationDataset]:
        row = self._client.select_one("evaluation_datasets", {"dataset_id": dataset_id})
        return self._row_to_dataset(_as_sqlite_row(row)) if row else None

    def list_datasets(self) -> List[EvaluationDataset]:
        rows = self._client.select("evaluation_datasets", order="created_at,dataset_id")
        return [self._row_to_dataset(_as_sqlite_row(r)) for r in rows]

    def save_run(self, run: EvaluationRun) -> None:
        record = {
            "run_id": run.run_id,
            "dataset_id": run.dataset_id,
            "dataset_name": run.dataset_name,
            "provider": run.provider,
            "summary_json": asdict(run.summary),
            "results_json": [asdict(c) for c in run.results],
            "created_at": _iso(run.created_at),
        }
        self._client.insert("evaluation_runs", record)

    def get_run(self, run_id: str) -> Optional[EvaluationRun]:
        row = self._client.select_one("evaluation_runs", {"run_id": run_id})
        return self._row_to_run(_as_sqlite_row(row)) if row else None

    def list_runs(self) -> List[EvaluationRun]:
        rows = self._client.select("evaluation_runs", order="created_at.desc,run_id")
        return [self._row_to_run(_as_sqlite_row(r)) for r in rows]

    def save_unanswered(self, item: UnansweredQuestion) -> None:
        record = {**asdict(item), "timestamp": _iso(item.timestamp)}
        record["retrieved_sources_json"] = record.pop("retrieved_sources")
        self._client.insert(
            "unanswered_questions", record, on_conflict="question_id", resolution="merge-duplicates"
        )

    def get_unanswered(self, question_id: str) -> Optional[UnansweredQuestion]:
        row = self._client.select_one("unanswered_questions", {"question_id": question_id})
        return self._row_to_unanswered(_as_sqlite_row(row)) if row else None

    def list_unanswered(self) -> List[UnansweredQuestion]:
        rows = self._client.select("unanswered_questions", order="timestamp.desc,question_id")
        return [self._row_to_unanswered(_as_sqlite_row(r)) for r in rows]


class SupabaseSettingsRepository:
    def __init__(self, client: SupabaseClient) -> None:
        self._client = client

    def set_setting(self, key: str, value: Any) -> None:
        record = {
            "setting_key": key,
            "value_json": value,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self._client.insert("app_settings", record, on_conflict="setting_key", resolution="merge-duplicates")

    def get_setting(self, key: str, default: Any = None) -> Any:
        row = self._client.select_one("app_settings", {"setting_key": key})
        return row["value_json"] if row else default


class SupabaseCallRecordRepository:
    def __init__(self, client: SupabaseClient) -> None:
        self._client = client

    def save(self, record: CallRecord) -> None:
        self._client.insert("call_records", asdict(record), on_conflict="call_id", resolution="merge-duplicates")

    def _find(self, filters: Dict[str, Any]) -> Optional[CallRecord]:
        row = self._client.select_one("call_records", filters)
        return CallRecord(**row) if row else None

    def get(self, call_id: str) -> Optional[CallRecord]:
        return self._find({"call_id": call_id})

    def find_by_external_id(self, external_id: str) -> Optional[CallRecord]:
        return self._find({"external_id": external_id})

    def list(self) -> "list[CallRecord]":
        rows = self._client.select("call_records", order="started_at.desc,call_id")
        return [CallRecord(**r) for r in rows]

    def delete(self, call_id: str) -> bool:
        return self._client.delete("call_records", {"call_id": call_id}) > 0


class SupabaseAuthRepository:
    _row_to_account = SQLiteAuthRepository._row_to_account

    def __init__(self, client: SupabaseClient) -> None:
        self._client = client

    def create_account(self, username: str, email: str, password_hash: str, role: str) -> AdminAccount:
        now = datetime.now(timezone.utc)
        account = AdminAccount(
            account_id=f"acct-{uuid.uuid4().hex[:12]}",
            username=username.strip().lower(),
            email=email.strip().lower(),
            password_hash=password_hash,
            role=role,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        try:
            self._client.insert(
                "admin_accounts", {**asdict(account), "created_at": _iso(now), "updated_at": _iso(now)}
            )
        except SupabaseError as exc:
            if exc.code == "23505":  # AuthService recognises duplicates by the word UNIQUE
                raise SupabaseError("UNIQUE constraint failed on admin_accounts.", 409, exc.code) from None
            raise
        return account

    def _account(self, filters: Dict[str, Any]) -> Optional[AdminAccount]:
        row = self._client.select_one("admin_accounts", filters)
        return self._row_to_account(row) if row else None

    def get_account_by_username(self, username: str) -> Optional[AdminAccount]:
        return self._account({"username": username.strip().lower()})

    def get_account_by_id(self, account_id: str) -> Optional[AdminAccount]:
        return self._account({"account_id": account_id})

    def count_accounts(self) -> int:
        return len(self._client.select("admin_accounts", columns="account_id", order="account_id"))

    def list_accounts(self) -> List[AdminAccount]:
        rows = self._client.select("admin_accounts", order="created_at,account_id")
        return [self._row_to_account(r) for r in rows]

    def create_session(
        self, token_hash: str, account_id: str, username: str, role: str, expires_at: datetime
    ) -> AdminSession:
        session = AdminSession(
            token_hash=token_hash,
            account_id=account_id,
            username=username,
            role=role,
            expires_at=expires_at,
            created_at=datetime.now(timezone.utc),
            revoked=False,
        )
        self._client.insert(
            "admin_sessions",
            {**asdict(session), "expires_at": _iso(expires_at), "created_at": _iso(session.created_at)},
        )
        return session

    def get_session(self, token_hash: str) -> Optional[AdminSession]:
        row = self._client.select_one("admin_sessions", {"token_hash": token_hash})
        if not row:
            return None
        return AdminSession(
            **{
                **row,
                "expires_at": datetime.fromisoformat(row["expires_at"]),
                "created_at": datetime.fromisoformat(row["created_at"]),
            }
        )

    def revoke_session(self, token_hash: str) -> bool:
        return self._client.update(
            "admin_sessions", {"token_hash": token_hash, "revoked": False}, {"revoked": True}
        ) > 0

    def write_audit_log(
        self,
        actor_username: str,
        action: str,
        resource: str,
        status: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> AuditLogEntry:
        entry = AuditLogEntry(
            log_id=f"log-{uuid.uuid4().hex[:12]}",
            actor_username=actor_username,
            action=action,
            resource=resource,
            status=status,
            details=details or {},
            created_at=datetime.now(timezone.utc),
        )
        record = {**asdict(entry), "created_at": _iso(entry.created_at)}
        record["details_json"] = record.pop("details")
        self._client.insert("audit_logs", record)
        return entry

    def list_audit_logs(self, limit: int = 100) -> List[AuditLogEntry]:
        rows = self._client.select("audit_logs", order="created_at.desc,log_id", limit=limit)
        return [
            AuditLogEntry(
                log_id=r["log_id"],
                actor_username=r["actor_username"],
                action=r["action"],
                resource=r["resource"],
                status=r["status"],
                details=r["details_json"],
                created_at=datetime.fromisoformat(r["created_at"]),
            )
            for r in rows
        ]


class SupabaseCallStateRepository(CallStateRepository):
    _row_to_session = SQLiteCallStateRepository._row_to_session

    def __init__(self, client: SupabaseClient) -> None:
        self._client = client

    def save_session(self, session: VoiceSessionRecord) -> None:
        record = {
            "session_id": session.session_id,
            "direction": session.direction,
            "state": session.state.value,
            "outcome": session.outcome.value if session.outcome else None,
            "failure_category": session.failure_category,
            "turn_count": session.turn_count,
            "interruption_count": session.interruption_count,
            "silence_count": session.silence_count,
            "language": session.language,
            "started_at": _iso(session.started_at),
            "ended_at": _iso(session.ended_at),
            "duration_ms": session.duration_ms,
            "transcript_json": [
                {**asdict(t), "timestamp": t.timestamp.isoformat()} for t in session.transcript
            ],
            "state_history_json": [
                {
                    "from_state": h.from_state.value if h.from_state else None,
                    "to_state": h.to_state.value,
                    "timestamp": h.timestamp.isoformat(),
                    "reason": h.reason,
                }
                for h in session.state_history
            ],
            "created_at": _iso(session.created_at),
            "updated_at": _iso(session.updated_at),
        }
        self._client.insert(
            "voice_simulations", record, on_conflict="session_id", resolution="merge-duplicates"
        )

    def get_session(self, session_id: str) -> Optional[VoiceSessionRecord]:
        row = self._client.select_one("voice_simulations", {"session_id": session_id})
        return self._row_to_session(_as_sqlite_row(row)) if row else None

    def list_sessions(self) -> List[VoiceSessionRecord]:
        rows = self._client.select("voice_simulations", order="created_at.desc,session_id")
        return [self._row_to_session(_as_sqlite_row(r)) for r in rows]

    def append_event(self, event: VoiceEventRecord) -> None:
        record = {
            "event_id": event.event_id,
            "session_id": event.session_id,
            "event_type": event.event_type,
            "timestamp": _iso(event.timestamp),
            "details_json": event.details,
        }
        self._client.insert("voice_events", record)

    def list_events(self, session_id: str) -> List[VoiceEventRecord]:
        rows = self._client.select("voice_events", {"session_id": session_id}, order="seq")
        return [
            VoiceEventRecord(
                event_id=r["event_id"],
                session_id=r["session_id"],
                event_type=r["event_type"],
                timestamp=datetime.fromisoformat(r["timestamp"]),
                details=r["details_json"],
            )
            for r in rows
        ]
