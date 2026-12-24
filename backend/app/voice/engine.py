"""Voice conversation engine bridging speech adapters to Diya's ConversationEngine."""

import asyncio
from dataclasses import dataclass
from typing import Optional

from app.ai.engine import ConversationEngine, ConversationResult
from app.voice.events import VoiceEventLogger
from app.voice.interruption import InterruptionManager
from app.voice.lifecycle import CallLifecycleManager
from app.voice.models import CallState, TranscriptTurn, VoiceSessionRecord
from app.voice.speech_adapters import (
    SpeechInputAdapter,
    SpeechInputMode,
    SpeechInputResult,
    SpeechOutputAdapter,
    SpeechOutputResult,
)


@dataclass(frozen=True)
class VoiceTurnResult:
    """Result of processing a single simulated voice turn."""

    speech_input: SpeechInputResult
    ai_result: Optional[ConversationResult]
    speech_output: Optional[SpeechOutputResult]
    clarification_prompt: Optional[str] = None


class VoiceConversationEngine:
    """Coordinates STT adapter -> ConversationEngine (RAG+LLM) -> TTS adapter."""

    def __init__(
        self,
        conversation_engine: ConversationEngine,
        speech_input: SpeechInputAdapter,
        speech_output: SpeechOutputAdapter,
        lifecycle: CallLifecycleManager,
        interruption_manager: InterruptionManager,
        event_logger: VoiceEventLogger,
    ) -> None:
        self._conversation_engine = conversation_engine
        self._speech_input = speech_input
        self._speech_output = speech_output
        self._lifecycle = lifecycle
        self._interruption = interruption_manager
        self._events = event_logger

    async def handle_utterance(
        self,
        session: VoiceSessionRecord,
        raw_text: str,
        language: str = "en",
        input_mode: SpeechInputMode = "normal",
        input_delay_seconds: float = 0.0,
        playback_duration_seconds: float = 0.0,
        simulate_playback_failure: bool = False,
    ) -> VoiceTurnResult:
        """Execute one full simulated voice turn using the existing ConversationEngine."""
        if session.state in {CallState.CONNECTED, CallState.WAITING_FOR_USER, CallState.INTERRUPTED}:
            self._lifecycle.transition(session, CallState.LISTENING, reason="User speech captured")

        speech_in = await self._speech_input.capture_utterance(
            raw_text=raw_text,
            language=language,
            mode=input_mode,
            delay_seconds=input_delay_seconds,
        )
        session.language = speech_in.language
        self._events.emit(
            session.session_id,
            "speech.input.received",
            {
                "language": speech_in.language,
                "is_empty": speech_in.is_empty,
                "is_unclear": speech_in.is_unclear,
                "confidence": speech_in.confidence,
            },
        )

        if speech_in.is_empty or speech_in.is_unclear:
            clarify = (
                "ക്ഷമിക്കണം, വ്യക്തമായില്ല. ദയവായി വീണ്ടും പറയാമോ?"
                if speech_in.language == "ml"
                else "Sorry, I couldn't hear that clearly. Could you please repeat?"
            )
            session.transcript.append(
                TranscriptTurn(
                    speaker="diya",
                    text=clarify,
                    language=speech_in.language,
                    timestamp=self._lifecycle.now(),
                )
            )
            self._lifecycle.transition(session, CallState.WAITING_FOR_USER, reason="Unclear or empty speech")
            return VoiceTurnResult(
                speech_input=speech_in,
                ai_result=None,
                speech_output=None,
                clarification_prompt=clarify,
            )

        session.transcript.append(
            TranscriptTurn(
                speaker="user",
                text=speech_in.text,
                language=speech_in.language,
                timestamp=self._lifecycle.now(),
            )
        )

        self._lifecycle.transition(session, CallState.PROCESSING, reason="AI processing started")
        self._events.emit(
            session.session_id,
            "ai.processing.started",
            {"language": speech_in.language},
        )

        ai_result = await self._conversation_engine.process_message(
            session_id=session.session_id,
            message=speech_in.text,
        )
        self._events.emit(
            session.session_id,
            "ai.processing.completed",
            {
                "provider": ai_result.provider,
                "grounded": ai_result.grounded,
                "confidence_level": ai_result.confidence_level,
            },
        )

        generation = self._interruption.next_generation(session.session_id)
        self._lifecycle.transition(session, CallState.SPEAKING, reason="Playback started")
        self._events.emit(
            session.session_id,
            "speech.output.started",
            {"language": speech_in.language},
        )

        playback_task = asyncio.create_task(
            self._speech_output.speak(
                text=ai_result.response,
                language=speech_in.language,
                duration_seconds=playback_duration_seconds,
                simulate_failure=simulate_playback_failure,
            )
        )
        self._interruption.register_playback(session.session_id, playback_task)
        try:
            speech_out = await playback_task
        finally:
            self._interruption.clear_playback(session.session_id)

        if speech_out.interrupted or not self._interruption.is_current_generation(session.session_id, generation):
            session.transcript.append(
                TranscriptTurn(
                    speaker="diya",
                    text=ai_result.response,
                    language=speech_in.language,
                    timestamp=self._lifecycle.now(),
                    interrupted=True,
                )
            )
            self._events.emit(
                session.session_id,
                "speech.output.interrupted",
                {"reason": "barge_in"},
            )
            return VoiceTurnResult(
                speech_input=speech_in,
                ai_result=ai_result,
                speech_output=speech_out,
            )

        session.turn_count += 1
        session.transcript.append(
            TranscriptTurn(
                speaker="diya",
                text=ai_result.response,
                language=speech_in.language,
                timestamp=self._lifecycle.now(),
                interrupted=False,
            )
        )
        self._events.emit(
            session.session_id,
            "speech.output.completed",
            {"audio_status": speech_out.audio_status},
        )
        self._lifecycle.transition(session, CallState.WAITING_FOR_USER, reason="Turn completed")

        return VoiceTurnResult(
            speech_input=speech_in,
            ai_result=ai_result,
            speech_output=speech_out,
        )
