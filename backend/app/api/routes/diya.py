"""Diya API v1 routes."""

from fastapi import APIRouter, Depends

from app.auth.rbac import require_roles
from app.schemas.conversation import (
    ChatRequest,
    ChatResponse,
    SessionHistoryResponse,
    SessionResetResponse,
)
from app.schemas.diya import (
    DiyaStatusResponse,
    TestMessageRequest,
    TestMessageResponse,
)
from app.schemas.prompts import (
    PromptConfigSchema,
    PromptPreviewResponse,
    PromptResponse,
)
from app.services.conversation_service import (
    ConversationService,
    get_conversation_service,
)
from app.services.diya_service import DiyaService, get_diya_service

router = APIRouter(prefix="/api/v1/diya", tags=["diya"])


@router.get(
    "/status",
    response_model=DiyaStatusResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def get_diya_status(
    service: DiyaService = Depends(get_diya_service),
) -> DiyaStatusResponse:
    """Return current Diya backend status and active provider."""
    return service.get_status()


@router.post(
    "/test-message",
    response_model=TestMessageResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def send_test_message(
    payload: TestMessageRequest,
    service: DiyaService = Depends(get_diya_service),
) -> TestMessageResponse:
    """Process a local test message and return a mock response."""
    return await service.handle_test_message(
        message=payload.message,
        session_id=payload.session_id,
    )


@router.post(
    "/chat",
    response_model=ChatResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def chat_with_diya(
    payload: ChatRequest,
    service: ConversationService = Depends(get_conversation_service),
) -> ChatResponse:
    """Send a message to the Diya AI Conversation Engine."""
    return await service.chat(
        session_id=payload.session_id,
        message=payload.message,
    )


@router.get(
    "/sessions/{session_id}",
    response_model=SessionHistoryResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def get_session_history(
    session_id: str,
    service: ConversationService = Depends(get_conversation_service),
) -> SessionHistoryResponse:
    """Retrieve conversation history for a session."""
    return service.get_session_history(session_id)


@router.delete(
    "/sessions/{session_id}",
    response_model=SessionResetResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def delete_session_history(
    session_id: str,
    service: ConversationService = Depends(get_conversation_service),
) -> SessionResetResponse:
    """Reset/clear conversation history for a session."""
    return service.reset_session(session_id)


@router.get(
    "/prompts",
    response_model=PromptResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def get_prompts(
    service: ConversationService = Depends(get_conversation_service),
) -> PromptResponse:
    """Retrieve the active Diya prompt configuration and rendered preview."""
    return service.get_prompts()


@router.put(
    "/prompts",
    response_model=PromptResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def update_prompts(
    payload: PromptConfigSchema,
    service: ConversationService = Depends(get_conversation_service),
) -> PromptResponse:
    """Update and save Diya's prompt configuration."""
    return service.update_prompts(payload)


@router.post(
    "/prompts/preview",
    response_model=PromptPreviewResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def preview_prompts(
    payload: PromptConfigSchema,
    service: ConversationService = Depends(get_conversation_service),
) -> PromptPreviewResponse:
    """Preview the rendered system prompt without saving."""
    return service.preview_prompts(payload)


@router.get(
    "/llm-metrics",
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def get_llm_metrics(
    service: ConversationService = Depends(get_conversation_service),
):
    """Return privacy-safe LLM observability metrics (no secrets or PII)."""
    return {"success": True, "metrics": service.get_llm_metrics()}
