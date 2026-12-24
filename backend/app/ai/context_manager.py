"""In-memory conversation context manager.

NOTE: Sessions are stored in local process memory for Stage 1/Task 4 development.
All in-memory sessions disappear when the backend server restarts.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List

from app.ai.provider_interface import ProviderMessage


class ContextError(Exception):
    """Raised when a session context operation fails."""


@dataclass(frozen=True)
class ContextEntry:
    """A single timestamped message in a conversation session."""

    role: str
    content: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class ContextManager:
    """Manages per-session conversation history with a configurable window.

    Uses an optional persistent session repository (e.g. SQLiteSessionRepository);
    falls back to in-memory storage when no repository is provided.
    """

    def __init__(
        self,
        max_history_messages: int = 10,
        session_repo: Any | None = None,
    ) -> None:
        if max_history_messages < 1:
            raise ContextError("max_history_messages must be at least 1.")
        self._max_history_messages = max_history_messages
        self._session_repo = session_repo
        self._sessions: Dict[str, List[ContextEntry]] = {}

    @property
    def max_history_messages(self) -> int:
        return self._max_history_messages

    def _validate_session_id(self, session_id: str) -> str:
        cleaned = session_id.strip() if isinstance(session_id, str) else ""
        if not cleaned:
            raise ContextError("session_id must not be empty.")
        return cleaned

    def get_history(self, session_id: str) -> List[ContextEntry]:
        """Return the stored message history for a session."""
        sid = self._validate_session_id(session_id)
        if self._session_repo is not None:
            return self._session_repo.get_messages(sid)
        return list(self._sessions.get(sid, []))

    def get_context_messages(self, session_id: str) -> List[ProviderMessage]:
        """Return windowed history formatted for AIProvider calls."""
        history = self.get_history(session_id)
        windowed = history[-self._max_history_messages :]
        return [
            ProviderMessage(role=entry.role, content=entry.content)
            for entry in windowed
        ]

    def append_turn(
        self,
        session_id: str,
        user_message: str,
        assistant_response: str,
    ) -> None:
        """Append a completed user/assistant turn and enforce the context window."""
        sid = self._validate_session_id(session_id)
        if not user_message.strip() or not assistant_response.strip():
            raise ContextError("Both user_message and assistant_response must be non-empty.")

        user_entry = ContextEntry(role="user", content=user_message.strip())
        assistant_entry = ContextEntry(role="assistant", content=assistant_response.strip())

        if self._session_repo is not None:
            self._session_repo.append_turn(
                sid, user_entry, assistant_entry, self._max_history_messages
            )
            return

        entries = self._sessions.setdefault(sid, [])
        entries.append(user_entry)
        entries.append(assistant_entry)

        if len(entries) > self._max_history_messages:
            self._sessions[sid] = entries[-self._max_history_messages :]

    def reset_session(self, session_id: str) -> bool:
        """Delete a session's history. Returns True if the session existed."""
        sid = self._validate_session_id(session_id)
        if self._session_repo is not None:
            return self._session_repo.reset_session(sid)
        return self._sessions.pop(sid, None) is not None

    def session_exists(self, session_id: str) -> bool:
        """Check whether a session currently has stored history."""
        sid = self._validate_session_id(session_id)
        if self._session_repo is not None:
            return self._session_repo.session_exists(sid)
        return sid in self._sessions

    def summarize_history(self, session_id: str, max_chars: int = 400) -> str:
        """Build a concise deterministic summary of user turns in the session."""
        history = self.get_history(session_id)
        user_turns = [entry.content.strip() for entry in history if entry.role == "user" and entry.content.strip()]
        if not user_turns:
            return ""
        summary = " | ".join(user_turns[-5:])
        return summary[:max_chars]
