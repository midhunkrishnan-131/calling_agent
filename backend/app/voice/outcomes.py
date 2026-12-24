"""Structured call outcome finalization and duration calculation."""

from typing import Optional

from app.voice.lifecycle import CallLifecycleManager, TERMINAL_STATES
from app.voice.models import CallOutcome, CallState, VoiceSessionRecord


class CallOutcomeManager:
    """Finalizes simulated call outcomes, failure categories, and durations."""

    def __init__(self, lifecycle: CallLifecycleManager) -> None:
        self._lifecycle = lifecycle

    def finalize(
        self,
        session: VoiceSessionRecord,
        outcome: CallOutcome,
        target_state: CallState = CallState.COMPLETED,
        failure_category: Optional[str] = None,
        reason: str = "",
    ) -> VoiceSessionRecord:
        if target_state not in TERMINAL_STATES:
            raise ValueError(f"Outcome target_state must be terminal, got {target_state.value}")

        if session.state != target_state:
            self._lifecycle.transition(session, target_state, reason=reason or outcome.value)

        now = self._lifecycle.now()
        session.outcome = outcome
        session.failure_category = failure_category
        session.ended_at = now
        session.updated_at = now
        if session.started_at is not None:
            session.duration_ms = round(
                max(0.0, (now - session.started_at).total_seconds() * 1000), 2
            )
        else:
            session.duration_ms = 0.0
        return session
