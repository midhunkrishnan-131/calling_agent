"""Conversation service managing AI ConversationEngine, RAG, and in-memory sessions."""

from functools import lru_cache
from typing import Any

from app.ai.context_manager import ContextManager
from app.ai.engine import ConversationEngine
from app.ai.llm_observability import LLMObservabilityTracker
from app.ai.mock_provider import MockAIProvider
from app.ai.prompt_manager import PromptConfig, PromptManager
from app.ai.provider_interface import AIProvider
from app.ai.sarvam_chat_provider import SarvamChatProvider
from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.knowledge.context_builder import ContextBuilder
from app.knowledge.retriever import KnowledgeRetriever
from app.monitoring import get_rag_metrics
from app.schemas.conversation import (
    ChatResponse,
    ConversationTurnSchema,
    KnowledgeSourceSchema,
    SessionHistoryResponse,
    SessionResetResponse,
)
from app.schemas.prompts import PromptConfigSchema, PromptPreviewResponse, PromptResponse
from app.services.evaluation_service import get_evaluation_service
from app.services.knowledge_service import get_knowledge_service

logger = get_logger("diya.conversation")

_GREETINGS = {"hi", "hello", "hello diya", "hey", "hey diya"}


class ConversationService:
    """Application service for stateful Diya chat, RAG grounding, and session management."""

    def __init__(
        self,
        settings: Settings | None = None,
        provider: AIProvider | None = None,
        prompt_manager: PromptManager | None = None,
        context_manager: ContextManager | None = None,
        knowledge_retriever: KnowledgeRetriever | None = None,
        evaluation_service: Any | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.provider = provider or self._build_provider()
        self.observability = LLMObservabilityTracker(
            last_provider=self.provider.provider_name,
            last_model=getattr(self.provider, "model_name", self.provider.provider_name),
        )
        self.prompt_manager = prompt_manager or PromptManager(
            store_path=self.settings.prompts_store_path
        )
        self.context_manager = context_manager or ContextManager(
            max_history_messages=self.settings.context_window_size
        )
        self.knowledge_retriever = (
            knowledge_retriever
            if knowledge_retriever is not None
            else get_knowledge_service().retriever
        )
        self.evaluation_service = evaluation_service
        self.engine = ConversationEngine(
            provider=self.provider,
            prompt_manager=self.prompt_manager,
            context_manager=self.context_manager,
            knowledge_retriever=self.knowledge_retriever,
            retrieval_top_k=self.settings.retrieval_top_k,
            retrieval_min_score=self.settings.retrieval_min_score,
            context_builder=ContextBuilder(
                max_context_chars=self.settings.max_rag_context_chars
            ),
            observability=self.observability,
            rag_metrics=get_rag_metrics(),
        )

    def _build_provider(self) -> AIProvider:
        if self.settings.ai_provider.strip().lower() == "sarvam_chat":
            return SarvamChatProvider(
                api_key=self.settings.sarvam_api_key,
                model_name=self.settings.llm_model,
                base_url=self.settings.sarvam_base_url,
                chat_path=self.settings.llm_chat_path,
                temperature=self.settings.llm_temperature,
                max_tokens=self.settings.llm_max_tokens,
                timeout_seconds=self.settings.llm_timeout_seconds,
            )
        return MockAIProvider()

    def get_llm_metrics(self) -> dict[str, Any]:
        """Return privacy-safe LLM observability metrics."""
        return self.observability.snapshot()

    async def chat(self, session_id: str, message: str) -> ChatResponse:
        """Process a user message through the RAG-enabled ConversationEngine."""
        logger.info(
            "Processing chat message",
            extra={"session_id": session_id},
        )
        result = await self.engine.process_message(
            session_id=session_id,
            message=message,
        )
        if (
            self.evaluation_service is not None
            and not result.grounded
            and message.strip().lower() not in _GREETINGS
        ):
            self.evaluation_service.record_unanswered(
                question=message,
                session_id=session_id,
                retrieved_sources=[],
                reason="No published knowledge chunk met retrieval_min_score.",
            )
        return ChatResponse(
            success=True,
            session_id=result.session_id,
            response=result.response,
            provider=result.provider,
            grounded=result.grounded,
            sources=[
                KnowledgeSourceSchema(
                    document_id=src.document_id,
                    chunk_id=src.chunk_id,
                    title=src.title,
                    score=src.score,
                    excerpt=src.excerpt,
                )
                for src in result.sources
            ],
        )

    def get_session_history(self, session_id: str) -> SessionHistoryResponse:
        """Return the stored in-memory conversation history for a session."""
        entries = self.context_manager.get_history(session_id)
        turns = [
            ConversationTurnSchema(
                role=entry.role,
                content=entry.content,
                timestamp=entry.timestamp,
            )
            for entry in entries
        ]
        return SessionHistoryResponse(
            success=True,
            session_id=session_id.strip(),
            message_count=len(turns),
            messages=turns,
        )

    def reset_session(self, session_id: str) -> SessionResetResponse:
        """Clear a session's in-memory conversation history."""
        existed = self.context_manager.reset_session(session_id)
        logger.info(
            "Reset conversation session",
            extra={"session_id": session_id},
        )
        detail = (
            "Session history cleared."
            if existed
            else "Session had no stored history; nothing to clear."
        )
        return SessionResetResponse(
            success=True,
            session_id=session_id.strip(),
            message=detail,
        )

    def get_prompts(self) -> PromptResponse:
        """Return current prompt configuration and rendered preview."""
        cfg = self.prompt_manager.get_config()
        return PromptResponse(
            success=True,
            prompts=PromptConfigSchema(
                identity=cfg.identity,
                business_info=cfg.business_info,
                communication_rules=cfg.communication_rules,
                language_instructions=cfg.language_instructions,
                response_tone=cfg.response_tone,
                safety_instructions=cfg.safety_instructions,
            ),
            preview=self.prompt_manager.build_system_prompt(),
        )

    def update_prompts(self, payload: PromptConfigSchema) -> PromptResponse:
        """Update and persist prompt configuration."""
        updated = self.prompt_manager.update_config(
            PromptConfig(
                identity=payload.identity,
                business_info=payload.business_info,
                communication_rules=payload.communication_rules,
                language_instructions=payload.language_instructions,
                response_tone=payload.response_tone,
                safety_instructions=payload.safety_instructions,
            )
        )
        return PromptResponse(
            success=True,
            prompts=PromptConfigSchema(
                identity=updated.identity,
                business_info=updated.business_info,
                communication_rules=updated.communication_rules,
                language_instructions=updated.language_instructions,
                response_tone=updated.response_tone,
                safety_instructions=updated.safety_instructions,
            ),
            preview=self.prompt_manager.build_system_prompt(),
        )

    def preview_prompts(self, payload: PromptConfigSchema) -> PromptPreviewResponse:
        """Render a prompt preview without saving."""
        rendered = PromptManager.render_prompt(
            PromptConfig(
                identity=payload.identity,
                business_info=payload.business_info,
                communication_rules=payload.communication_rules,
                language_instructions=payload.language_instructions,
                response_tone=payload.response_tone,
                safety_instructions=payload.safety_instructions,
            )
        )
        return PromptPreviewResponse(success=True, preview=rendered)


@lru_cache
def get_conversation_service() -> ConversationService:
    """Return a shared ConversationService for the configured storage backend."""
    from app.repositories import factory

    settings = get_settings()
    return ConversationService(
        settings=settings,
        prompt_manager=PromptManager(prompt_repo=factory.prompt_repository(settings)),
        context_manager=ContextManager(
            max_history_messages=settings.context_window_size,
            session_repo=factory.session_repository(settings),
        ),
        evaluation_service=get_evaluation_service(),
    )
