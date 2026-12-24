"""Pydantic schemas for Prompt Manager endpoints."""

from pydantic import BaseModel, Field, field_validator


class PromptConfigSchema(BaseModel):
    """Structured prompt configuration fields."""

    identity: str = Field(..., min_length=1, max_length=2000)
    business_info: str = Field(..., min_length=1, max_length=4000)
    communication_rules: str = Field(..., min_length=1, max_length=2000)
    language_instructions: str = Field(..., min_length=1, max_length=2000)
    response_tone: str = Field(..., min_length=1, max_length=1000)
    safety_instructions: str = Field(..., min_length=1, max_length=2000)

    @field_validator(
        "identity",
        "business_info",
        "communication_rules",
        "language_instructions",
        "response_tone",
        "safety_instructions",
    )
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Prompt field must not be empty or whitespace only.")
        return cleaned


class PromptResponse(BaseModel):
    """Response for GET / PUT /api/v1/diya/prompts."""

    success: bool
    prompts: PromptConfigSchema
    preview: str


class PromptPreviewResponse(BaseModel):
    """Response for POST /api/v1/diya/prompts/preview."""

    success: bool
    preview: str
