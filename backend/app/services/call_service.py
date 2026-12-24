"""Stores calls, their recordings and lead status."""

import threading
import uuid
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

from app.core.config import get_settings
from app.repositories import factory
from app.repositories.call_repository import CallRecord
from app.services.lead_detection import suggest_lead

AUDIO_TYPES = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".webm": "audio/webm",
}
MAX_RECORDING_BYTES = 25 * 1024 * 1024
LEAD_STATUSES = ("", "interested", "follow_up", "converted", "not_interested")
OPEN_LEADS = {"interested", "follow_up", "converted"}


class CallError(ValueError):
    """The request cannot be applied to a call record."""


class CallNotFoundError(CallError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class CallService:
    def __init__(self, repository, recordings_dir: Path) -> None:
        self.repository = repository
        self.recordings_dir = Path(recordings_dir)
        self._sync_lock = threading.Lock()
        self.last_sync_at = ""
        self.last_sync_error = ""

    def _new(self, external_id: str = "") -> CallRecord:
        call_id, now = f"call-{uuid.uuid4().hex[:16]}", _now()
        return CallRecord(call_id, external_id or call_id, now, now, now)

    def record_started(self, external_id: str, phone: str = "") -> CallRecord:
        record = self.repository.find_by_external_id(external_id)
        if record is None:
            record = self._new(external_id)
            record.status = "in_progress"
        record.phone = phone or record.phone
        record.updated_at = _now()
        self.repository.save(record)
        return record

    def record_ended(
        self,
        external_id: str,
        status: str,
        duration_seconds: float,
        turns: List[Dict[str, str]],
        phone: str = "",
        recording_url: str = "",
    ) -> CallRecord:
        record = self.repository.find_by_external_id(external_id) or self._new(external_id)
        record.status = status
        record.duration_seconds = duration_seconds
        record.ended_at = record.updated_at = _now()
        record.transcript_json = turns or record.transcript_json
        record.phone = phone or record.phone
        if recording_url.startswith("https://"):
            record.recording_url = recording_url
        if record.lead_set_by in ("", "diya"):  # never override a person's choice
            record.lead_status, record.lead_reason = suggest_lead(record.transcript_json)
            record.lead_set_by = "diya" if record.lead_status else ""
        self.repository.save(record)
        return record

    def add_manual(
        self,
        phone: str,
        contact_name: str,
        direction: str,
        lead_status: str,
        notes: str,
        username: str,
        filename: str = "",
        audio: bytes = b"",
    ) -> CallRecord:
        self._check_status(lead_status)
        if not phone.strip():
            raise CallError("Enter a phone number.")
        record = self._new()
        record.phone, record.contact_name = phone.strip(), contact_name.strip()
        record.direction, record.notes = direction, notes.strip()
        record.lead_status = lead_status
        record.lead_set_by = username if lead_status else ""
        if filename:
            suffix = Path(filename).suffix.lower()
            if suffix not in AUDIO_TYPES:
                raise CallError("The recording must be an MP3, WAV, M4A, OGG or WEBM file.")
            if not audio or len(audio) > MAX_RECORDING_BYTES:
                raise CallError("The recording must be between 1 byte and 25 MB.")
            self.recordings_dir.mkdir(parents=True, exist_ok=True)
            record.recording_file = record.call_id + suffix  # never the uploaded name
            (self.recordings_dir / record.recording_file).write_bytes(audio)
        self.repository.save(record)
        return record

    def do_not_call(self, phone: str) -> bool:
        """True if the latest decision recorded for this number is "not interested"."""
        digits = phone[-10:]
        for record in self.repository.list():  # newest first
            if record.lead_status and "".join(filter(str.isdigit, record.phone)).endswith(digits):
                return record.lead_status == "not_interested"
        return False

    def sync_from_sarvam(self, client, days: int) -> Dict[str, int]:
        """Copy calls, transcripts and recordings Sarvam holds into this dashboard."""
        with self._sync_lock:
            try:
                end = datetime.now(timezone.utc)
                counts = {"calls": 0, "recordings": 0}
                for item in client.list_interactions(end - timedelta(days=days), end):
                    counts["calls"] += self._sync_one(client, item, counts)
            except Exception as exc:
                self.last_sync_error = str(exc) if str(exc).startswith("Sarvam") else type(exc).__name__
                raise
            self.last_sync_at, self.last_sync_error = _now(), ""
            return counts

    def _sync_one(self, client, item: Dict, counts: Dict[str, int]) -> int:
        external_id = str(item.get("interaction_id") or "")
        if not external_id:
            return 0
        # Webhooks may have saved the same call under the id without its date prefix.
        record = self.repository.find_by_external_id(external_id) or self.repository.find_by_external_id(
            external_id.rpartition("/")[2]
        )
        is_new = record is None
        if record is None:
            record = self._new(external_id)
        before = (record.duration_seconds, record.recording_file, len(record.transcript_json), record.status)

        record.external_id = external_id
        record.phone = str(item.get("user_contact") or record.phone)
        name = str(item.get("user_identifier") or "")
        if not record.contact_name and any(c.isalpha() for c in name) and "@" not in name:
            record.contact_name = name[:100]
        record.direction = {"inbound": "incoming", "outbound": "outgoing"}.get(
            item.get("channel_direction"), record.direction
        )
        record.duration_seconds = float(item.get("duration_in_seconds") or 0)
        record.status = "completed" if record.duration_seconds else "no_answer"
        for field, source in (("started_at", "start_datetime"), ("ended_at", "end_datetime")):
            if value := item.get(source):
                # Sarvam reports UTC without an offset.
                parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                setattr(record, field, (parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)).isoformat())
        if turns := item.get("original_transcript"):
            record.transcript_json = [
                {"role": "assistant" if t.get("role") == "agent" else "user", "content": str(t.get("text", ""))}
                for t in turns
            ]
        if record.lead_set_by in ("", "diya"):
            record.lead_status, record.lead_reason = suggest_lead(record.transcript_json)
            record.lead_set_by = "diya" if record.lead_status else ""

        if record.duration_seconds and not record.recording_file:
            if audio := client.download_recording(external_id):
                self.recordings_dir.mkdir(parents=True, exist_ok=True)
                record.recording_file = f"{record.call_id}.wav"
                (self.recordings_dir / record.recording_file).write_bytes(audio)
                counts["recordings"] += 1

        after = (record.duration_seconds, record.recording_file, len(record.transcript_json), record.status)
        if is_new or before != after:
            record.updated_at = _now()
            self.repository.save(record)
        return int(is_new)

    def list_calls(self, leads_only: bool = False) -> List[CallRecord]:
        records = self.repository.list()
        return [r for r in records if r.lead_status in OPEN_LEADS] if leads_only else records

    def get(self, call_id: str) -> CallRecord:
        record = self.repository.get(call_id)
        if record is None:
            raise CallNotFoundError("Call not found.")
        return record

    def update(
        self,
        call_id: str,
        username: str,
        lead_status: Optional[str] = None,
        contact_name: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> CallRecord:
        record = self.get(call_id)
        if lead_status is not None and lead_status != record.lead_status:
            self._check_status(lead_status)
            record.lead_status, record.lead_set_by = lead_status, username
        if contact_name is not None:
            record.contact_name = contact_name.strip()
        if notes is not None:
            record.notes = notes.strip()
        record.updated_at = _now()
        self.repository.save(record)
        return record

    def recording_path(self, call_id: str) -> Path:
        record = self.get(call_id)
        path = self.recordings_dir / Path(record.recording_file).name
        if not record.recording_file or not path.is_file():
            raise CallNotFoundError("This call has no stored recording.")
        return path

    def delete(self, call_id: str) -> None:
        record = self.get(call_id)
        if record.recording_file:
            (self.recordings_dir / Path(record.recording_file).name).unlink(missing_ok=True)
        self.repository.delete(call_id)

    @staticmethod
    def _check_status(lead_status: str) -> None:
        if lead_status not in LEAD_STATUSES:
            raise CallError("Unknown lead status.")


@lru_cache
def get_call_service() -> CallService:
    settings = get_settings()
    # Recordings stay on this server's disk with either storage backend.
    return CallService(
        factory.call_record_repository(settings),
        Path(settings.sqlite_db_path).parent / "recordings",
    )
