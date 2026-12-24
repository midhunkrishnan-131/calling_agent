"""Voice simulation domain models, call states, outcomes, and structured events."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional


class CallState(str, Enum):
    """Supported call lifecycle states for Stage 7F voice simulation."""

    CREATED = "CREATED"
    INITIALIZING = "INITIALIZING"
    RINGING = "RINGING"
    CONNECTED = "CONNECTED"
    LISTENING = "LISTENING"
    PROCESSING = "PROCESSING"
    SPEAKING = "SPEAKING"
    INTERRUPTED = "INTERRUPTED"
    WAITING_FOR_USER = "WAITING_FOR_USER"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class CallOutcome(str, Enum):
    """Structured call termination outcomes."""

    SUCCESS = "SUCCESS"
    NO_ANSWER = "NO_ANSWER"
    BUSY = "BUSY"
    CONNECTION_FAILED = "CONNECTION_FAILED"
    USER_HANGUP = "USER_HANGUP"
    AGENT_HANGUP = "AGENT_HANGUP"
    SILENCE_TIMEOUT = "SILENCE_TIMEOUT"
    SPEECH_RECOGNITION_FAILED = "SPEECH_RECOGNITION_FAILED"
    AI_PROCESSING_FAILED = "AI_PROCESSING_FAILED"
    PLAYBACK_FAILED = "PLAYBACK_FAILED"
    CANCELLED = "CANCELLED"


CallDirection = Literal["incoming", "outgoing"]


@dataclass(frozen=True)
class StateTransitionRecord:
    """Timestamped record of a validated call state transition."""

    from_state: Optional[CallState]
    to_state: CallState
    timestamp: datetime
    reason: str = ""


@dataclass(frozen=True)
class TranscriptTurn:
    """Single voice transcript entry."""

    speaker: Literal["user", "diya", "system"]
    text: str
    language: str
    timestamp: datetime
    interrupted: bool = False


@dataclass(frozen=True)
class VoiceEventRecord:
    """Structured voice simulation event."""

    event_id: str
    session_id: str
    event_type: str
    timestamp: datetime
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class VoiceSessionRecord:
    """Persistent state of a simulated voice call session."""

    session_id: str
    direction: CallDirection
    state: CallState = CallState.CREATED
    outcome: Optional[CallOutcome] = None
    failure_category: Optional[str] = None
    turn_count: int = 0
    interruption_count: int = 0
    silence_count: int = 0
    language: str = "en"
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    duration_ms: Optional[float] = None
    transcript: List[TranscriptTurn] = field(default_factory=list)
    state_history: List[StateTransitionRecord] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
