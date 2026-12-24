"""Diya status and test-message schemas."""

from pydantic import BaseModel, Field, field_validator


class DiyaStatusResponse(BaseModel):
    """Schema returned by GET /api/v1/diya/status."""

    agent: str
    status: str
    provider: str


class TestMessageRequest(BaseModel):
    """Schema for POST /api/v1/diya/test-message requests."""

    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str = Field(..., min_length=1, max_length=128)

    @field_validator("message", "session_id")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        """Reject whitespace-only strings and normalize surrounding whitespace."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty or whitespace only.")
        return cleaned


class TestMessageResponse(BaseModel):
    """Schema returned by POST /api/v1/diya/test-message."""

    success: bool
    message: str
    session_id: str
    provider: str
