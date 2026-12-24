"""Pydantic schemas for Stage 7F local voice simulation API."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class CreateVoiceSimulationRequest(BaseModel):
    direction: Literal["incoming", "outgoing"] = "outgoing"
    language: Literal["en", "ml", "manglish"] = "en"
    session_id: Optional[str] = Field(default=None, max_length=80)


class StartVoiceSimulationRequest(BaseModel):
    scenario: Literal["answered", "no_answer", "busy", "connection_failed"] = "answered"


class VoiceUtteranceRequest(BaseModel):
    text: str = Field(default="", max_length=4000)
    language: Optional[Literal["en", "ml", "manglish"]] = None
    input_mode: Literal["normal", "empty", "unclear", "delayed", "repeated", "recognition_error"] = "normal"
    input_delay_seconds: float = Field(default=0.0, ge=0.0, le=2.0)
    playback_duration_seconds: float = Field(default=0.0, ge=0.0, le=2.0)
    simulate_playback_failure: bool = False


class VoiceInterruptRequest(BaseModel):
    new_utterance: Optional[str] = Field(default=None, max_length=4000)
    language: Optional[Literal["en", "ml", "manglish"]] = None


class VoiceSilenceRequest(BaseModel):
    silence_type: Literal["no_initial_response", "short_pause", "long_silence", "speech_timeout"] = "long_silence"
    elapsed_waiting_seconds: float = Field(default=0.0, ge=0.0, le=300.0)


class VoiceHangupRequest(BaseModel):
    actor: Literal["user", "agent", "cancel"] = "user"


class TranscriptTurnSchema(BaseModel):
    speaker: str
    text: str
    language: str
    timestamp: datetime
    interrupted: bool = False


class StateTransitionSchema(BaseModel):
    from_state: Optional[str] = None
    to_state: str
    timestamp: datetime
    reason: str = ""


class VoiceSimulationResponse(BaseModel):
    session_id: str
    direction: str
    state: str
    outcome: Optional[str] = None
    failure_category: Optional[str] = None
    turn_count: int
    interruption_count: int
    silence_count: int
    language: str
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    duration_ms: Optional[float] = None
    transcript: List[TranscriptTurnSchema] = Field(default_factory=list)
    state_history: List[StateTransitionSchema] = Field(default_factory=list)
    simulated: bool = True


class VoiceEventSchema(BaseModel):
    event_id: str
    session_id: str
    event_type: str
    timestamp: datetime
    details: Dict[str, Any] = Field(default_factory=dict)


class VoiceSimulationListResponse(BaseModel):
    simulations: List[VoiceSimulationResponse]
    total: int


class VoiceEventsResponse(BaseModel):
    session_id: str
    events: List[VoiceEventSchema]
    total: int
