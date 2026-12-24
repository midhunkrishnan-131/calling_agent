"""High-level orchestrator for simulated voice call sessions."""

import logging
import uuid
from typing import List, Literal, Optional

from app.ai.provider_interface import AIProviderError
from app.voice.events import VoiceEventLogger
from app.voice.interruption import InterruptionManager
from app.voice.lifecycle import CallLifecycleManager, TERMINAL_STATES
from app.voice.models import (
    CallDirection,
    CallOutcome,
    CallState,
    TranscriptTurn,
    VoiceEventRecord,
    VoiceSessionRecord,
)
from app.voice.outcomes import CallOutcomeManager
from app.voice.repository import CallStateRepository
from app.voice.silence import SilenceDetector, SilenceType
from app.voice.speech_adapters import (
    SpeechInputMode,
    SpeechPlaybackError,
    SpeechRecognitionError,
)
from app.voice.engine import VoiceConversationEngine
from app.monitoring import VoiceMetricsTracker

StartScenario = Literal["answered", "no_answer", "busy", "connection_failed"]
HangupActor = Literal["user", "agent", "cancel"]

logger = logging.getLogger("diya.voice")


class VoiceSessionNotFoundError(KeyError):
    """Raised when a voice simulation session does not exist."""


class VoiceSessionManager:
    """Coordinates voice simulation creation, lifecycle, turns, silence, barge-in, and outcomes."""

    def __init__(
        self,
        repository: CallStateRepository,
        lifecycle: CallLifecycleManager,
        voice_engine: VoiceConversationEngine,
        interruption_manager: InterruptionManager,
        silence_detector: SilenceDetector,
        outcome_manager: CallOutcomeManager,
        event_logger: VoiceEventLogger,
        metrics_tracker: VoiceMetricsTracker | None = None,
    ) -> None:
        self._repo = repository
        self._lifecycle = lifecycle
        self._engine = voice_engine
        self._interruption = interruption_manager
        self._silence = silence_detector
        self._outcomes = outcome_manager
        self._events = event_logger
        self._metrics = metrics_tracker

    def _require_session(self, session_id: str) -> VoiceSessionRecord:
        session = self._repo.get_session(session_id)
        if session is None:
            raise VoiceSessionNotFoundError(f"Voice simulation '{session_id}' not found.")
        return session

    def create_simulation(
        self,
        direction: CallDirection = "outgoing",
        language: str = "en",
        session_id: Optional[str] = None,
    ) -> VoiceSessionRecord:
        sid = (session_id or "").strip() or f"voice-{uuid.uuid4().hex[:12]}"
        now = self._lifecycle.now()
        session = VoiceSessionRecord(
            session_id=sid,
            direction=direction,
            state=CallState.CREATED,
            language=language,
            created_at=now,
            updated_at=now,
        )
        self._repo.save_session(session)
        if self._metrics is not None:
            self._metrics.record_created()
        self._events.emit(
            sid,
            "call.created",
            {"direction": direction, "language": language},
        )
        return session

    def start_simulation(
        self,
        session_id: str,
        scenario: StartScenario = "answered",
    ) -> VoiceSessionRecord:
        session = self._require_session(session_id)
        self._lifecycle.transition(session, CallState.INITIALIZING, reason=f"Starting {session.direction} call")
        self._events.emit(session_id, "call.initializing", {"scenario": scenario})

        if scenario == "connection_failed":
            self._outcomes.finalize(
                session,
                outcome=CallOutcome.CONNECTION_FAILED,
                target_state=CallState.FAILED,
                failure_category="connection",
                reason="Simulated connection failure",
            )
            self._repo.save_session(session)
            self._events.emit(session_id, "call.failed", {"outcome": CallOutcome.CONNECTION_FAILED.value})
            return session

        self._lifecycle.transition(session, CallState.RINGING, reason="Simulated ringing")
        self._events.emit(session_id, "call.ringing", {"direction": session.direction})

        if scenario == "no_answer":
            self._outcomes.finalize(
                session,
                outcome=CallOutcome.NO_ANSWER,
                target_state=CallState.COMPLETED,
                reason="Simulated no answer",
            )
            self._repo.save_session(session)
            self._events.emit(session_id, "call.completed", {"outcome": CallOutcome.NO_ANSWER.value})
            return session

        if scenario == "busy":
            self._outcomes.finalize(
                session,
                outcome=CallOutcome.BUSY,
                target_state=CallState.COMPLETED,
                reason="Simulated busy line",
            )
            self._repo.save_session(session)
            self._events.emit(session_id, "call.completed", {"outcome": CallOutcome.BUSY.value})
            return session

        session.started_at = self._lifecycle.now()
        self._lifecycle.transition(session, CallState.CONNECTED, reason="Simulated call answered")
        self._events.emit(session_id, "call.connected", {"direction": session.direction})
        self._lifecycle.transition(session, CallState.LISTENING, reason="Ready for user speech")
        self._repo.save_session(session)
        if self._metrics is not None:
            self._metrics.record_transition(session.state.value)
        return session

    async def process_utterance(
        self,
        session_id: str,
        text: str,
        language: Optional[str] = None,
        input_mode: SpeechInputMode = "normal",
        input_delay_seconds: float = 0.0,
        playback_duration_seconds: float = 0.0,
        simulate_playback_failure: bool = False,
    ) -> VoiceSessionRecord:
        session = self._require_session(session_id)
        lang = language or session.language
        try:
            import time as _t
            _t0 = _t.perf_counter()
            await self._engine.handle_utterance(
                session=session,
                raw_text=text,
                language=lang,
                input_mode=input_mode,
                input_delay_seconds=input_delay_seconds,
                playback_duration_seconds=playback_duration_seconds,
                simulate_playback_failure=simulate_playback_failure,
            )
            if self._metrics is not None:
                self._metrics.record_turn_latencies(
                    engine_ms=(_t.perf_counter() - _t0) * 1000,
                    speech_adapter_ms=(input_delay_seconds + playback_duration_seconds) * 1000,
                )
        except SpeechRecognitionError as exc:
            self._outcomes.finalize(
                session,
                outcome=CallOutcome.SPEECH_RECOGNITION_FAILED,
                target_state=CallState.FAILED,
                failure_category="speech_input",
                reason=str(exc),
            )
            self._events.emit(session_id, "call.failed", {"outcome": CallOutcome.SPEECH_RECOGNITION_FAILED.value})
            logger.error(
                "Voice call %s failed: %s", session_id, exc,
                extra={"error_code": "SPEECH_RECOGNITION_FAILED"},
            )
        except SpeechPlaybackError as exc:
            self._outcomes.finalize(
                session,
                outcome=CallOutcome.PLAYBACK_FAILED,
                target_state=CallState.FAILED,
                failure_category="speech_output",
                reason=str(exc),
            )
            self._events.emit(session_id, "call.failed", {"outcome": CallOutcome.PLAYBACK_FAILED.value})
            logger.error(
                "Voice call %s failed: %s", session_id, exc,
                extra={"error_code": "PLAYBACK_FAILED"},
            )
        except AIProviderError as exc:
            self._outcomes.finalize(
                session,
                outcome=CallOutcome.AI_PROCESSING_FAILED,
                target_state=CallState.FAILED,
                failure_category="ai_provider",
                reason=str(exc),
            )
            self._events.emit(session_id, "call.failed", {"outcome": CallOutcome.AI_PROCESSING_FAILED.value})
            logger.error(
                "Voice call %s failed: %s", session_id, exc,
                extra={"error_code": "AI_PROCESSING_FAILED"},
            )
        self._repo.save_session(session)
        if self._metrics is not None:
            self._metrics.record_transition(session.state.value)
        return session

    async def interrupt_simulation(
        self,
        session_id: str,
        new_utterance: Optional[str] = None,
        language: Optional[str] = None,
    ) -> VoiceSessionRecord:
        session = self._require_session(session_id)
        await self._interruption.interrupt(session_id)
        session.interruption_count += 1
        if self._metrics is not None:
            self._metrics.record_interruption()

        if session.state not in TERMINAL_STATES and session.state != CallState.INTERRUPTED:
            if self._lifecycle.can_transition(session.state, CallState.INTERRUPTED):
                self._lifecycle.transition(session, CallState.INTERRUPTED, reason="User barge-in")
            else:
                # Allow barge-in when waiting/listening by moving to INTERRUPTED only from valid states
                self._events.emit(
                    session_id,
                    "speech.output.interrupted",
                    {"interruption_count": session.interruption_count, "note": "pre_speech_barge_in"},
                )

        if session.state == CallState.INTERRUPTED:
            self._events.emit(
                session_id,
                "speech.output.interrupted",
                {"interruption_count": session.interruption_count},
            )
            self._lifecycle.transition(session, CallState.LISTENING, reason="Listening after barge-in")

        self._repo.save_session(session)

        if new_utterance and new_utterance.strip():
            return await self.process_utterance(
                session_id=session_id,
                text=new_utterance,
                language=language or session.language,
            )
        return session

    def simulate_silence(
        self,
        session_id: str,
        silence_type: SilenceType = "long_silence",
        elapsed_waiting_seconds: float = 0.0,
    ) -> VoiceSessionRecord:
        session = self._require_session(session_id)
        decision = self._silence.evaluate(
            current_silence_count=session.silence_count,
            silence_type=silence_type,
            language=session.language,
            elapsed_waiting_seconds=elapsed_waiting_seconds,
        )
        session.silence_count = decision.silence_count
        if self._metrics is not None:
            self._metrics.record_silence()
        self._events.emit(
            session_id,
            "call.silence.detected",
            {
                "silence_type": silence_type,
                "silence_count": decision.silence_count,
                "should_terminate": decision.should_terminate,
            },
        )
        if decision.retry_message:
            session.transcript.append(
                TranscriptTurn(
                    speaker="diya",
                    text=decision.retry_message,
                    language=session.language,
                    timestamp=self._lifecycle.now(),
                )
            )
        if decision.should_terminate:
            self._outcomes.finalize(
                session,
                outcome=CallOutcome.SILENCE_TIMEOUT,
                target_state=CallState.COMPLETED,
                reason=decision.reason,
            )
            self._events.emit(session_id, "call.completed", {"outcome": CallOutcome.SILENCE_TIMEOUT.value})
        elif session.state == CallState.LISTENING:
            self._lifecycle.transition(session, CallState.WAITING_FOR_USER, reason=decision.reason)

        self._repo.save_session(session)
        if self._metrics is not None:
            self._metrics.record_transition(session.state.value)
        return session

    def hangup_simulation(
        self,
        session_id: str,
        actor: HangupActor = "user",
    ) -> VoiceSessionRecord:
        session = self._require_session(session_id)
        if session.state in TERMINAL_STATES:
            return session

        if actor == "cancel":
            self._outcomes.finalize(
                session,
                outcome=CallOutcome.CANCELLED,
                target_state=CallState.CANCELLED,
                reason="Simulation cancelled",
            )
            self._events.emit(session_id, "call.completed", {"outcome": CallOutcome.CANCELLED.value})
        elif actor == "agent":
            outcome = CallOutcome.SUCCESS if session.turn_count > 0 else CallOutcome.AGENT_HANGUP
            self._outcomes.finalize(
                session,
                outcome=outcome,
                target_state=CallState.COMPLETED,
                reason="Agent ended call",
            )
            self._events.emit(session_id, "call.completed", {"outcome": outcome.value})
        else:
            outcome = CallOutcome.SUCCESS if session.turn_count > 0 else CallOutcome.USER_HANGUP
            self._outcomes.finalize(
                session,
                outcome=outcome,
                target_state=CallState.COMPLETED,
                reason="User hung up",
            )
            self._events.emit(session_id, "call.completed", {"outcome": outcome.value})

        self._repo.save_session(session)
        if self._metrics is not None:
            self._metrics.record_transition(session.state.value)
        return session

    def get_simulation(self, session_id: str) -> VoiceSessionRecord:
        return self._require_session(session_id)

    def list_simulations(self) -> List[VoiceSessionRecord]:
        return self._repo.list_sessions()

    def get_events(self, session_id: str) -> List[VoiceEventRecord]:
        self._require_session(session_id)
        return self._repo.list_events(session_id)
