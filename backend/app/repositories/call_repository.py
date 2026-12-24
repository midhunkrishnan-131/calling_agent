"""Call records (who Diya spoke to, the recording and lead status)."""

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

import json

from app.repositories.sqlite_db import SQLiteDatabase


@dataclass
class CallRecord:
    call_id: str
    external_id: str  # Sarvam interaction_id, or the call_id for calls added by hand
    started_at: str
    created_at: str
    updated_at: str
    contact_name: str = ""
    phone: str = ""
    direction: str = ""
    status: str = "completed"
    ended_at: Optional[str] = None
    duration_seconds: float = 0.0
    transcript_json: List[Dict[str, str]] = field(default_factory=list)
    recording_file: str = ""  # file name inside the recordings folder
    recording_url: str = ""  # recording hosted by the provider
    lead_status: str = ""  # "", interested, follow_up, converted, not_interested
    lead_reason: str = ""
    lead_set_by: str = ""  # "diya" (suggested) or an admin username
    notes: str = ""


class SQLiteCallRecordRepository:
    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db

    def save(self, record: CallRecord) -> None:
        row = asdict(record)
        row["transcript_json"] = json.dumps(record.transcript_json, ensure_ascii=False)
        columns = ", ".join(row)
        updates = ", ".join(f"{c}=excluded.{c}" for c in row if c != "call_id")
        with self._db.connection() as conn:
            conn.execute(
                f"INSERT INTO call_records ({columns}) VALUES ({', '.join('?' * len(row))}) "
                f"ON CONFLICT(call_id) DO UPDATE SET {updates}",
                tuple(row.values()),
            )

    def _find(self, column: str, value: str) -> Optional[CallRecord]:
        with self._db.connection() as conn:
            row = conn.execute(f"SELECT * FROM call_records WHERE {column} = ?", (value,)).fetchone()
        return _record(dict(row)) if row else None

    def get(self, call_id: str) -> Optional[CallRecord]:
        return self._find("call_id", call_id)

    def find_by_external_id(self, external_id: str) -> Optional[CallRecord]:
        return self._find("external_id", external_id)

    def list(self) -> List[CallRecord]:
        with self._db.connection() as conn:
            rows = conn.execute("SELECT * FROM call_records ORDER BY started_at DESC").fetchall()
        return [_record(dict(r)) for r in rows]

    def delete(self, call_id: str) -> bool:
        with self._db.connection() as conn:
            return conn.execute("DELETE FROM call_records WHERE call_id = ?", (call_id,)).rowcount > 0


def _record(row: Dict[str, Any]) -> CallRecord:
    if isinstance(row["transcript_json"], str):
        row["transcript_json"] = json.loads(row["transcript_json"])
    return CallRecord(**row)
