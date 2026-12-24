"""Response validation and sanitization for AI provider outputs."""

from dataclasses import dataclass

from app.ai.provider_interface import ProviderResponse


class InvalidAIResponseError(Exception):
    """Raised when an AI provider returns an empty or invalid response."""


@dataclass(frozen=True)
class ValidatedResponse:
    """Validated and sanitized AI response."""

    content: str
    provider: str


class ResponseHandler:
    """Validates and normalizes responses returned by an AIProvider."""

    def validate(self, provider_response: ProviderResponse | None) -> ValidatedResponse:
        """Ensure the provider response is well-formed and non-empty."""
        if provider_response is None:
            raise InvalidAIResponseError("AI provider returned no response.")

        if not isinstance(provider_response.content, str):
            raise InvalidAIResponseError("AI provider response content must be text.")

        cleaned_content = provider_response.content.strip()
        if not cleaned_content:
            raise InvalidAIResponseError("AI provider returned an empty response.")

        cleaned_provider = (
            provider_response.provider.strip()
            if isinstance(provider_response.provider, str)
            else ""
        )
        if not cleaned_provider:
            raise InvalidAIResponseError("AI provider name is missing.")

        return ValidatedResponse(
            content=cleaned_content,
            provider=cleaned_provider,
        )
