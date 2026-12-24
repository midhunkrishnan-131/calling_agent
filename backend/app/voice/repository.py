"""Repository interface and SQLite persistence for voice simulation sessions and events."""

import json
from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional

from app.repositories.sqlite_db import SQLiteDatabase
from app.voice.models import (
    CallOutcome,
    CallState,
    StateTransitionRecord,
    TranscriptTurn,
    VoiceEventRecord,
    VoiceSessionRecord,
)


class CallStateRepository(ABC):
    """Persistence boundary for voice simulation sessions and events."""

    @abstractmethod
    def save_session(self, session: VoiceSessionRecord) -> None:
        """Create or update a voice simulation session."""

    @abstractmethod
    def get_session(self, session_id: str) -> Optional[VoiceSessionRecord]:
        """Retrieve a voice simulation session by ID."""

    @abstractmethod
    def list_sessions(self) -> List[VoiceSessionRecord]:
        """List all voice simulation sessions ordered by most recent."""

    @abstractmethod
    def append_event(self, event: VoiceEventRecord) -> None:
        """Persist a structured voice event."""

    @abstractmethod
    def list_events(self, session_id: str) -> List[VoiceEventRecord]:
        """List structured events for a session in chronological order."""


class SQLiteCallStateRepository(CallStateRepository):
    """SQLite-backed CallStateRepository for Stage 7F local simulation."""

    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db

    def save_session(self, session: VoiceSessionRecord) -> None:
        transcript_json = json.dumps(
            [
                {
                    "speaker": t.speaker,
                    "text": t.text,
                    "language": t.language,
                    "timestamp": t.timestamp.isoformat(),
                    "interrupted": t.interrupted,
                }
                for t in session.transcript
            ],
            ensure_ascii=False,
        )
        history_json = json.dumps(
            [
                {
                    "from_state": h.from_state.value if h.from_state else None,
                    "to_state": h.to_state.value,
                    "timestamp": h.timestamp.isoformat(),
                    "reason": h.reason,
                }
                for h in session.state_history
            ]
        )
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO voice_simulations (
                    session_id, direction, state, outcome, failure_category,
                    turn_count, interruption_count, silence_count, language,
                    started_at, ended_at, duration_ms, transcript_json,
                    state_history_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    state = excluded.state,
                    outcome = excluded.outcome,
                    failure_category = excluded.failure_category,
                    turn_count = excluded.turn_count,
                    interruption_count = excluded.interruption_count,
                    silence_count = excluded.silence_count,
                    language = excluded.language,
                    started_at = excluded.started_at,
                    ended_at = excluded.ended_at,
                    duration_ms = excluded.duration_ms,
                    transcript_json = excluded.transcript_json,
                    state_history_json = excluded.state_history_json,
                    updated_at = excluded.updated_at
                """,
                (
                    session.session_id,
                    session.direction,
                    session.state.value,
                    session.outcome.value if session.outcome else None,
                    session.failure_category,
                    session.turn_count,
                    session.interruption_count,
                    session.silence_count,
                    session.language,
                    session.started_at.isoformat() if session.started_at else None,
                    session.ended_at.isoformat() if session.ended_at else None,
                    session.duration_ms,
                    transcript_json,
                    history_json,
                    session.created_at.isoformat(),
                    session.updated_at.isoformat(),
                ),
            )

    def _row_to_session(self, row: object) -> VoiceSessionRecord:
        transcript = [
            TranscriptTurn(
                speaker=item["speaker"],
                text=item["text"],
                language=item["language"],
                timestamp=datetime.fromisoformat(item["timestamp"]),
                interrupted=bool(item.get("interrupted", False)),
            )
            for item in json.loads(row["transcript_json"])
        ]
        state_history = [
            StateTransitionRecord(
                from_state=CallState(item["from_state"]) if item["from_state"] else None,
                to_state=CallState(item["to_state"]),
                timestamp=datetime.fromisoformat(item["timestamp"]),
                reason=item.get("reason", ""),
            )
            for item in json.loads(row["state_history_json"])
        ]
        return VoiceSessionRecord(
            session_id=row["session_id"],
            direction=row["direction"],
            state=CallState(row["state"]),
            outcome=CallOutcome(row["outcome"]) if row["outcome"] else None,
            failure_category=row["failure_category"],
            turn_count=int(row["turn_count"]),
            interruption_count=int(row["interruption_count"]),
            silence_count=int(row["silence_count"]),
            language=row["language"],
            started_at=datetime.fromisoformat(row["started_at"]) if row["started_at"] else None,
            ended_at=datetime.fromisoformat(row["ended_at"]) if row["ended_at"] else None,
            duration_ms=row["duration_ms"],
            transcript=transcript,
            state_history=state_history,
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def get_session(self, session_id: str) -> Optional[VoiceSessionRecord]:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM voice_simulations WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        return self._row_to_session(row) if row is not None else None

    def list_sessions(self) -> List[VoiceSessionRecord]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM voice_simulations ORDER BY created_at DESC"
            ).fetchall()
        return [self._row_to_session(r) for r in rows]

    def append_event(self, event: VoiceEventRecord) -> None:
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO voice_events (event_id, session_id, event_type, timestamp, details_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.session_id,
                    event.event_type,
                    event.timestamp.isoformat(),
                    json.dumps(event.details, ensure_ascii=False),
                ),
            )

    def list_events(self, session_id: str) -> List[VoiceEventRecord]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM voice_events WHERE session_id = ? ORDER BY rowid ASC",
                (session_id,),
            ).fetchall()
        return [
            VoiceEventRecord(
                event_id=r["event_id"],
                session_id=r["session_id"],
                event_type=r["event_type"],
                timestamp=datetime.fromisoformat(r["timestamp"]),
                details=json.loads(r["details_json"]),
            )
            for r in rows
        ]
