"""Abstract AI provider interface and structured provider types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncIterator, Dict, List, Optional


class AIProviderError(Exception):
    """Raised when an AI provider fails to generate a valid response."""

    def __init__(self, message: str, provider: str = "unknown") -> None:
        super().__init__(message)
        self.provider = provider


class AIProviderAuthError(AIProviderError):
    """Raised when LLM provider authentication fails or API key is missing."""


class AIProviderRateLimitError(AIProviderError):
    """Raised when LLM provider returns HTTP 429 rate limiting."""


class AIProviderTimeoutError(AIProviderError):
    """Raised when LLM provider request times out."""


@dataclass(frozen=True)
class ProviderMessage:
    """Single conversation message passed to an AI provider."""

    role: str
    content: str


@dataclass(frozen=True)
class ProviderResponse:
    """Structured response returned by an AI provider."""

    content: str
    provider: str
    metadata: Dict[str, str] | None = None
    model: str = ""
    latency_ms: float = 0.0
    usage: Optional[Dict[str, int]] = None


class AIProvider(ABC):
    """Abstract interface for AI response providers (mock, Sarvam Chat, etc.)."""

    provider_name: str = "abstract"
    model_name: str = "mock"

    @abstractmethod
    async def generate_response(
        self,
        system_instructions: str,
        messages: List[ProviderMessage],
    ) -> ProviderResponse:
        """Generate a structured response given system instructions and history."""

    async def generate_stream(
        self,
        system_instructions: str,
        messages: List[ProviderMessage],
    ) -> AsyncIterator[str]:
        """Yield response text chunks; defaults to single-chunk non-streaming fallback."""
        res = await self.generate_response(system_instructions, messages)
        yield res.content


class SarvamAIProviderStub(AIProvider):
    """Placeholder interface for Sarvam Voice Agents (Samvaad) live call hook."""

    provider_name: str = "sarvam"

    async def generate_response(
        self,
        system_instructions: str,
        messages: List[ProviderMessage],
    ) -> ProviderResponse:
        raise AIProviderError(
            "Sarvam AI voice agent direct text generation is not enabled via this stub.",
            provider=self.provider_name,
        )
