"""Sarvam Conversation Adapter and MockSarvamProvider for local testing."""

from typing import Any, Dict, Literal, Optional

from app.ai.context_manager import ContextManager
from app.ai.prompt_manager import PromptManager
from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.integrations.sarvam.config import SarvamConfig
from app.integrations.sarvam.exceptions import (
    SarvamClientError,
    SarvamInvalidResponseError,
    SarvamTimeoutError,
)
from app.integrations.sarvam.schemas import (
    SarvamOnEndRequest,
    SarvamOnStartRequest,
    SarvamToolQueryRequest,
    SarvamTranscriptResponse,
    SarvamTranscriptTurn,
)
from app.integrations.sarvam.webhook_handler import EventDeduplicator
from app.knowledge.retriever import KnowledgeRetriever
from app.repositories import factory
from app.services.knowledge_service import get_knowledge_service

logger = get_logger("diya.integrations.sarvam.adapter")

MockScenario = Literal[
    "success",
    "failure",
    "timeout",
    "invalid_response",
]


class MockSarvamProvider:
    """Mock Sarvam provider simulating API responses, failures, timeouts, and webhooks."""

    def __init__(
        self,
        scenario: MockScenario = "success",
        deduplicator: EventDeduplicator | None = None,
    ) -> None:
        self.scenario = scenario
        self.deduplicator = deduplicator or EventDeduplicator()

    async def fetch_transcript(
        self,
        interaction_id: str,
    ) -> SarvamTranscriptResponse:
        """Simulate Sarvam Analytics Get Transcript API under configured scenario."""
        if self.scenario == "timeout":
            raise SarvamTimeoutError("Simulated Sarvam API timeout.")
        if self.scenario == "failure":
            raise SarvamClientError("Simulated Sarvam API 500 failure.")
        if self.scenario == "invalid_response":
            raise SarvamInvalidResponseError("Simulated malformed Sarvam API response.")

        return SarvamTranscriptResponse(
            interaction_id=interaction_id,
            messages=[
                SarvamTranscriptTurn(turn_id=1, role="user", content="Hello Diya"),
                SarvamTranscriptTurn(
                    turn_id=2, role="assistant", content="Hello! How can I help?"
                ),
            ],
        )

    def simulate_on_end_webhook(
        self,
        interaction_id: str,
        status: Literal["connected", "no_answer", "busy", "failed", "completed"] = "completed",
    ) -> Dict[str, Any]:
        """Simulate an incoming `on_end` webhook with duplicate event detection."""
        event_key = f"mock_on_end:{interaction_id}:{status}"
        is_dup = self.deduplicator.is_duplicate(event_key)
        return {
            "interaction_id": interaction_id,
            "status": status,
            "duplicate": is_dup,
        }


class SarvamConversationAdapter:
    """Bridges Diya's PromptManager, KnowledgeRetriever, and ContextManager to Sarvam hooks."""

    def __init__(
        self,
        settings: Settings | None = None,
        prompt_manager: PromptManager | None = None,
        knowledge_retriever: KnowledgeRetriever | None = None,
        context_manager: ContextManager | None = None,
        deduplicator: EventDeduplicator | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.config = SarvamConfig.from_settings(self.settings)
        # Same saved prompts as the dashboard.
        self.prompt_manager = prompt_manager or PromptManager(
            prompt_repo=factory.prompt_repository(self.settings)
        )
        self.knowledge_retriever = (
            knowledge_retriever
            if knowledge_retriever is not None
            else get_knowledge_service().retriever
        )
        self.context_manager = context_manager or ContextManager(
            max_history_messages=self.settings.context_window_size
        )
        self.deduplicator = deduplicator or EventDeduplicator()

    def build_on_start_variables(
        self, payload: SarvamOnStartRequest
    ) -> Dict[str, Any]:
        """Prepare verified `on_start` agent_variables from Diya's PromptManager."""
        event_key = f"on_start:{payload.interaction_id}"
        if self.deduplicator.is_duplicate(event_key):
            return {
                "success": True,
                "duplicate": True,
                "interaction_id": payload.interaction_id,
                "agent_variables": {},
            }

        cfg = self.prompt_manager.get_config()
        logger.info(
            "Prepared Sarvam on_start context",
            extra={"session_id": payload.interaction_id},
        )
        return {
            "success": True,
            "duplicate": False,
            "interaction_id": payload.interaction_id,
            "agent_variables": {
                "diya_identity": cfg.identity,
                "diya_business_info": cfg.business_info,
                "diya_tone": cfg.response_tone,
                "diya_safety_rules": cfg.safety_instructions,
                "diya_language": payload.language_name or "English",
            },
        }

    def execute_tool_query(self, payload: SarvamToolQueryRequest) -> Dict[str, Any]:
        """Execute verified mid-call `run` API tool lookup via Diya KnowledgeRetriever."""
        chunks = self.knowledge_retriever.search(
            query=payload.query,
            top_k=self.settings.retrieval_top_k,
            mode="hybrid",
            category=payload.category,
            published_only=True,
            min_score=self.settings.retrieval_min_score,
        )
        if not chunks:
            return {
                "success": True,
                "grounded": False,
                "answer_context": (
                    "No verified company knowledge was found for this question. "
                    "Politely inform the caller and do not invent company details."
                ),
                "sources": [],
            }

        facts = " | ".join(c.content for c in chunks)
        return {
            "success": True,
            "grounded": True,
            "answer_context": facts,
            "sources": [
                {
                    "document_id": c.document_id,
                    "chunk_id": c.chunk_id,
                    "title": c.metadata.get("title", "Unknown"),
                    "score": c.score,
                }
                for c in chunks
            ],
        }

    def ingest_on_end_transcript(self, payload: SarvamOnEndRequest) -> Dict[str, Any]:
        """Record `on_end` transcript turns into ContextManager with duplicate protection."""
        event_key = f"on_end:{payload.interaction_id}:{payload.status}"
        if self.deduplicator.is_duplicate(event_key):
            return {
                "success": True,
                "duplicate": True,
                "interaction_id": payload.interaction_id,
                "status": payload.status,
                "turns_recorded": 0,
            }

        turns = payload.interaction_transcript
        i = 0
        while i + 1 < len(turns):
            u_turn = turns[i]
            a_turn = turns[i + 1]
            if u_turn.content.strip() and a_turn.content.strip():
                self.context_manager.append_turn(
                    session_id=payload.interaction_id,
                    user_message=u_turn.content,
                    assistant_response=a_turn.content,
                )
            i += 2

        logger.info(
            "Processed Sarvam on_end transcript",
            extra={"session_id": payload.interaction_id},
        )
        return {
            "success": True,
            "duplicate": False,
            "interaction_id": payload.interaction_id,
            "status": payload.status,
            "duration": payload.duration,
            "turns_recorded": len(turns),
        }
