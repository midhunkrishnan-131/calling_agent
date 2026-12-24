"""Pydantic schemas for AI Conversation Engine endpoints."""

from datetime import datetime
from typing import List

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    """Request schema for POST /api/v1/diya/chat."""

    session_id: str = Field(..., min_length=1, max_length=128)
    message: str = Field(..., min_length=1, max_length=4000)

    @field_validator("session_id", "message")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        """Reject empty or whitespace-only values."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty or whitespace only.")
        return cleaned


class KnowledgeSourceSchema(BaseModel):
    """Retrieved knowledge attribution included in grounded chat responses."""

    document_id: str
    chunk_id: str
    title: str
    score: float
    excerpt: str


class ChatResponse(BaseModel):
    """Response schema for POST /api/v1/diya/chat."""

    success: bool
    session_id: str
    response: str
    provider: str
    grounded: bool = False
    sources: List[KnowledgeSourceSchema] = Field(default_factory=list)


class ConversationTurnSchema(BaseModel):
    """Single message turn inside a session history response."""

    role: str
    content: str
    timestamp: datetime


class SessionHistoryResponse(BaseModel):
    """Response schema for GET /api/v1/diya/sessions/{session_id}."""

    success: bool
    session_id: str
    message_count: int
    messages: List[ConversationTurnSchema]


class SessionResetResponse(BaseModel):
    """Response schema for DELETE /api/v1/diya/sessions/{session_id}."""

    success: bool
    session_id: str
    message: str
