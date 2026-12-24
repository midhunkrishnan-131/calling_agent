"""AI response generation interface and Stage 1 mock implementation."""

from abc import ABC, abstractmethod


class ResponseGenerator(ABC):
    """Abstract interface for AI response generation."""

    provider_name: str = "abstract"

    @abstractmethod
    async def generate(self, message: str, session_id: str) -> str:
        """Generate a response for the given user message and session."""


class MockResponseGenerator(ResponseGenerator):
    """Deterministic mock response generator for local Stage 1 development."""

    provider_name: str = "mock"

    async def generate(self, message: str, session_id: str) -> str:
        """Return a deterministic mock reply without calling any external AI."""
        normalized = message.strip().lower()
        if normalized in {"hi", "hello", "hello diya", "hey", "hey diya"}:
            return "Hello! How can I help you?"
        return f"[Mock Diya] Received your message: {message}"
