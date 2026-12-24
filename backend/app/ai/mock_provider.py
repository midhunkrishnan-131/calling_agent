"""Mock AI provider for local development and testing."""

from typing import List

from app.ai.provider_interface import (
    AIProvider,
    AIProviderError,
    ProviderMessage,
    ProviderResponse,
)

RETRIEVED_FACTS_MARKER = "[RETRIEVED KNOWLEDGE FACTS]"
NO_KNOWLEDGE_MARKER = "[NO RELEVANT KNOWLEDGE FOUND]"


class MockAIProvider(AIProvider):
    """Deterministic mock AI provider that never calls external AI services."""

    provider_name: str = "mock"

    async def generate_response(
        self,
        system_instructions: str,
        messages: List[ProviderMessage],
    ) -> ProviderResponse:
        if not system_instructions.strip():
            raise AIProviderError(
                "System instructions cannot be empty.",
                provider=self.provider_name,
            )
        if not messages:
            raise AIProviderError(
                "Conversation messages cannot be empty.",
                provider=self.provider_name,
            )

        latest_user_message = messages[-1].content.strip()
        normalized = latest_user_message.lower()
        turn_count = sum(1 for msg in messages if msg.role == "user")

        if normalized in {"hi", "hello", "hello diya", "hey", "hey diya"}:
            reply = "Hello! I am Diya (mock mode). How can I help you today?"
        elif RETRIEVED_FACTS_MARKER in system_instructions:
            facts_block = system_instructions.split(RETRIEVED_FACTS_MARKER, 1)[1].strip()
            reply = (
                f"Mock response from Diya (turn {turn_count}, grounded): "
                f"Based on verified knowledge: {facts_block}"
            )
        elif NO_KNOWLEDGE_MARKER in system_instructions:
            reply = (
                f"Mock response from Diya (turn {turn_count}): "
                f"No verified company knowledge was found for '{latest_user_message}', "
                "so I cannot provide specific company details without a matching source."
            )
        elif "service" in normalized:
            reply = "Mock response from Diya: I can help answer questions and assist with your requests."
        else:
            reply = (
                f"Mock response from Diya (turn {turn_count}): "
                f"Received '{latest_user_message}'."
            )

        return ProviderResponse(
            content=reply,
            provider=self.provider_name,
            metadata={"mode": "mock"},
        )
