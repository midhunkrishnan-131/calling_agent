"""Service layer orchestrating Diya status and test-message handling."""

from app.ai.generator import MockResponseGenerator, ResponseGenerator
from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.schemas.diya import DiyaStatusResponse, TestMessageResponse

logger = get_logger("diya.service")


class DiyaService:
    """Application service for Diya operations."""

    def __init__(
        self,
        settings: Settings | None = None,
        generator: ResponseGenerator | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.generator = generator or MockResponseGenerator()

    def get_status(self) -> DiyaStatusResponse:
        """Return current Diya agent status and active provider."""
        return DiyaStatusResponse(
            agent="diya",
            status=self.settings.app_env,
            provider=self.generator.provider_name,
        )

    async def handle_test_message(
        self, message: str, session_id: str
    ) -> TestMessageResponse:
        """Process a test message using the configured response generator."""
        logger.info(
            "Handling test message",
            extra={"session_id": session_id},
        )
        reply = await self.generator.generate(message=message, session_id=session_id)
        return TestMessageResponse(
            success=True,
            message=reply,
            session_id=session_id,
            provider=self.generator.provider_name,
        )


def get_diya_service() -> DiyaService:
    """FastAPI dependency provider for DiyaService."""
    return DiyaService()
