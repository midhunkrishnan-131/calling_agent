"""Call lifecycle state machine with strict transition validation."""

from datetime import datetime, timezone
from typing import Callable, Dict, Set

from app.voice.models import CallState, StateTransitionRecord, VoiceSessionRecord


class InvalidStateTransitionError(ValueError):
    """Raised when an invalid call state transition is attempted."""


TERMINAL_STATES: Set[CallState] = {
    CallState.COMPLETED,
    CallState.FAILED,
    CallState.CANCELLED,
}

VALID_TRANSITIONS: Dict[CallState, Set[CallState]] = {
    CallState.CREATED: {
        CallState.INITIALIZING,
        CallState.CANCELLED,
        CallState.FAILED,
    },
    CallState.INITIALIZING: {
        CallState.RINGING,
        CallState.CONNECTED,
        CallState.FAILED,
        CallState.CANCELLED,
    },
    CallState.RINGING: {
        CallState.CONNECTED,
        CallState.COMPLETED,
        CallState.FAILED,
        CallState.CANCELLED,
    },
    CallState.CONNECTED: {
        CallState.LISTENING,
        CallState.SPEAKING,
        CallState.WAITING_FOR_USER,
        CallState.COMPLETED,
        CallState.FAILED,
        CallState.CANCELLED,
    },
    CallState.LISTENING: {
        CallState.PROCESSING,
        CallState.WAITING_FOR_USER,
        CallState.COMPLETED,
        CallState.FAILED,
        CallState.CANCELLED,
    },
    CallState.PROCESSING: {
        CallState.SPEAKING,
        CallState.INTERRUPTED,
        CallState.WAITING_FOR_USER,
        CallState.COMPLETED,
        CallState.FAILED,
        CallState.CANCELLED,
    },
    CallState.SPEAKING: {
        CallState.LISTENING,
        CallState.WAITING_FOR_USER,
        CallState.INTERRUPTED,
        CallState.COMPLETED,
        CallState.FAILED,
        CallState.CANCELLED,
    },
    CallState.INTERRUPTED: {
        CallState.LISTENING,
        CallState.PROCESSING,
        CallState.WAITING_FOR_USER,
        CallState.COMPLETED,
        CallState.FAILED,
        CallState.CANCELLED,
    },
    CallState.WAITING_FOR_USER: {
        CallState.LISTENING,
        CallState.PROCESSING,
        CallState.SPEAKING,
        CallState.COMPLETED,
        CallState.FAILED,
        CallState.CANCELLED,
    },
    CallState.COMPLETED: set(),
    CallState.FAILED: set(),
    CallState.CANCELLED: set(),
}


class CallLifecycleManager:
    """Validates and records state transitions for simulated voice calls."""

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def now(self) -> datetime:
        return self._clock()

    def can_transition(self, current: CallState, target: CallState) -> bool:
        return target in VALID_TRANSITIONS.get(current, set())

    def transition(
        self,
        session: VoiceSessionRecord,
        target: CallState,
        reason: str = "",
    ) -> StateTransitionRecord:
        if not self.can_transition(session.state, target):
            raise InvalidStateTransitionError(
                f"Invalid call state transition: {session.state.value} -> {target.value}"
            )
        ts = self.now()
        record = StateTransitionRecord(
            from_state=session.state,
            to_state=target,
            timestamp=ts,
            reason=reason,
        )
        session.state = target
        session.updated_at = ts
        session.state_history.append(record)
        return record
