"""Structured voice event logger (never logs secrets or full auth tokens)."""

import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from app.core.logging import get_logger
from app.voice.models import VoiceEventRecord
from app.voice.repository import CallStateRepository

logger = get_logger("diya.voice.events")


class VoiceEventLogger:
    """Persists and logs structured voice simulation lifecycle events."""

    def __init__(
        self,
        repository: CallStateRepository,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._repository = repository
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def emit(
        self,
        session_id: str,
        event_type: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> VoiceEventRecord:
        safe_details = {
            k: v
            for k, v in (details or {}).items()
            if k.lower() not in {"api_key", "token", "password", "authorization"}
        }
        event = VoiceEventRecord(
            event_id=f"vev-{uuid.uuid4().hex[:12]}",
            session_id=session_id,
            event_type=event_type,
            timestamp=self._clock(),
            details=safe_details,
        )
        self._repository.append_event(event)
        logger.info(
            f"Voice event: {event_type}",
            extra={"session_id": session_id},
        )
        return event
