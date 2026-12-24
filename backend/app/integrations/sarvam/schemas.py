"""Verified Pydantic schemas for Sarvam AI Voice Agent contracts."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class SarvamOnStartRequest(BaseModel):
    """Payload for Sarvam `on_start` lifecycle webhook."""

    interaction_id: str = Field(..., min_length=1, max_length=128)
    caller_number: Optional[str] = None
    language_name: Optional[str] = "English"
    agent_variables: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("interaction_id")
    @classmethod
    def not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("interaction_id must not be blank.")
        return cleaned


class SarvamToolQueryRequest(BaseModel):
    """Payload for Sarvam mid-call `run` API tool webhook."""

    interaction_id: str = Field(..., min_length=1, max_length=128)
    query: str = Field(..., min_length=1, max_length=1000)
    category: Optional[str] = None

    @field_validator("interaction_id", "query")
    @classmethod
    def not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class SarvamTranscriptTurn(BaseModel):
    """Single turn inside a Sarvam `interaction_transcript`."""

    turn_id: Optional[int] = None
    role: str
    content: str = ""
    language_name: Optional[str] = None


class SarvamOnEndRequest(BaseModel):
    """Payload for Sarvam `on_end` post-call webhook."""

    interaction_id: str = Field(..., min_length=1, max_length=128)
    attempt_id: Optional[str] = None
    status: Literal["connected", "no_answer", "busy", "failed", "completed"]
    duration: float = Field(default=0.0, ge=0.0)
    final_agent_variables: Dict[str, Any] = Field(default_factory=dict)
    # Not confirmed against Sarvam's documentation; used only when present.
    caller_number: Optional[str] = Field(default=None, max_length=30)
    recording_url: Optional[str] = Field(default=None, max_length=2000)
    interaction_transcript: List[SarvamTranscriptTurn] = Field(default_factory=list)

    @field_validator("interaction_id")
    @classmethod
    def not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("interaction_id must not be blank.")
        return cleaned


class SarvamTranscriptResponse(BaseModel):
    """Validated response schema for Sarvam Analytics Get Transcript API."""

    interaction_id: str
    messages: List[SarvamTranscriptTurn] = Field(default_factory=list)
