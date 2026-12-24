"""Evaluation runner executing datasets against the ConversationEngine."""

import time
import uuid
from datetime import datetime, timezone
from typing import List

from app.ai.context_manager import ContextManager
from app.ai.engine import ConversationEngine
from app.ai.prompt_manager import PromptManager
from app.ai.provider_interface import AIProvider
from app.evaluation.metrics import score_case, summarize_results
from app.evaluation.models import (
    CaseEvaluationResult,
    EvaluationDataset,
    EvaluationRun,
)
from app.knowledge.retriever import KnowledgeRetriever


class EvaluationRunner:
    """Runs evaluation datasets against an isolated ConversationEngine instance."""

    def __init__(
        self,
        provider: AIProvider,
        prompt_manager: PromptManager,
        knowledge_retriever: KnowledgeRetriever,
        retrieval_top_k: int = 3,
        retrieval_min_score: float = 0.15,
    ) -> None:
        self._provider = provider
        self._prompt_manager = prompt_manager
        self._knowledge_retriever = knowledge_retriever
        self._retrieval_top_k = retrieval_top_k
        self._retrieval_min_score = retrieval_min_score

    async def run_dataset(self, dataset: EvaluationDataset) -> EvaluationRun:
        """Execute all test cases in a dataset and return a scored EvaluationRun."""
        run_id = f"evalrun-{uuid.uuid4().hex[:10]}"
        results: List[CaseEvaluationResult] = []

        for case in dataset.test_cases:
            # Fresh isolated ContextManager per test case so sessions never leak
            engine = ConversationEngine(
                provider=self._provider,
                prompt_manager=self._prompt_manager,
                context_manager=ContextManager(max_history_messages=10),
                knowledge_retriever=self._knowledge_retriever,
                retrieval_top_k=self._retrieval_top_k,
                retrieval_min_score=self._retrieval_min_score,
            )
            session_id = f"{run_id}-{case.test_id}"
            turns = [case.user_question, *case.follow_up_turns]

            start = time.perf_counter()
            had_error = False
            actual_response = ""
            grounded = False
            retrieved_sources = []

            try:
                last_result = None
                for turn_msg in turns:
                    last_result = await engine.process_message(
                        session_id=session_id,
                        message=turn_msg,
                    )
                if last_result is not None:
                    actual_response = last_result.response
                    grounded = last_result.grounded
                    retrieved_sources = [
                        {
                            "document_id": s.document_id,
                            "chunk_id": s.chunk_id,
                            "title": s.title,
                            "score": s.score,
                        }
                        for s in last_result.sources
                    ]
            except Exception as exc:
                had_error = True
                actual_response = f"Evaluation execution error: {type(exc).__name__}"

            latency_ms = (time.perf_counter() - start) * 1000
            passed, metrics, failure_reason = score_case(
                case=case,
                actual_response=actual_response,
                grounded=grounded,
                retrieved_sources=retrieved_sources,
                latency_ms=latency_ms,
                had_error=had_error,
                turn_count=len(turns),
            )
            results.append(
                CaseEvaluationResult(
                    test_id=case.test_id,
                    category=case.category,
                    user_question=case.user_question,
                    expected_behavior=case.expected_behavior,
                    actual_response=actual_response,
                    passed=passed,
                    grounded=grounded,
                    retrieved_sources=retrieved_sources,
                    metrics=metrics,
                    failure_reason=failure_reason,
                )
            )

        summary = summarize_results(results)
        return EvaluationRun(
            run_id=run_id,
            dataset_id=dataset.dataset_id,
            dataset_name=dataset.name,
            provider=self._provider.provider_name,
            summary=summary,
            results=results,
            created_at=datetime.now(timezone.utc),
        )
