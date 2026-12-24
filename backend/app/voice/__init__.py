"""Stage 7F modular voice-agent simulation package."""

from app.voice.engine import VoiceConversationEngine, VoiceTurnResult
from app.voice.events import VoiceEventLogger
from app.voice.interruption import InterruptionManager
from app.voice.lifecycle import CallLifecycleManager, InvalidStateTransitionError, VALID_TRANSITIONS
from app.voice.models import (
    CallDirection,
    CallOutcome,
    CallState,
    StateTransitionRecord,
    TranscriptTurn,
    VoiceEventRecord,
    VoiceSessionRecord,
)
from app.voice.outcomes import CallOutcomeManager
from app.voice.repository import CallStateRepository, SQLiteCallStateRepository
from app.voice.session_manager import VoiceSessionManager, VoiceSessionNotFoundError
from app.voice.silence import SilenceDecision, SilenceDetector, SilencePolicy
from app.voice.speech_adapters import (
    MockSpeechInputAdapter,
    MockSpeechOutputAdapter,
    SpeechInputAdapter,
    SpeechInputResult,
    SpeechOutputAdapter,
    SpeechOutputResult,
    SpeechPlaybackError,
    SpeechRecognitionError,
)

__all__ = [
    "CallDirection",
    "CallLifecycleManager",
    "CallOutcome",
    "CallOutcomeManager",
    "CallState",
    "CallStateRepository",
    "InterruptionManager",
    "InvalidStateTransitionError",
    "MockSpeechInputAdapter",
    "MockSpeechOutputAdapter",
    "SQLiteCallStateRepository",
    "SilenceDecision",
    "SilenceDetector",
    "SilencePolicy",
    "SpeechInputAdapter",
    "SpeechInputResult",
    "SpeechOutputAdapter",
    "SpeechOutputResult",
    "SpeechPlaybackError",
    "SpeechRecognitionError",
    "StateTransitionRecord",
    "TranscriptTurn",
    "VALID_TRANSITIONS",
    "VoiceConversationEngine",
    "VoiceEventLogger",
    "VoiceEventRecord",
    "VoiceSessionManager",
    "VoiceSessionNotFoundError",
    "VoiceSessionRecord",
    "VoiceTurnResult",
]
