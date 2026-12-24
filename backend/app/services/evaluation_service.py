"""Service layer for AI evaluation, regression comparison, and unanswered tracking."""

import uuid
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Dict, List, Optional

from app.ai.mock_provider import MockAIProvider
from app.ai.prompt_manager import PromptManager
from app.ai.provider_interface import AIProvider
from app.core.config import Settings, get_settings
from app.evaluation.models import (
    EvaluationDataset,
    EvaluationRun,
    EvaluationTestCase,
    UnansweredQuestion,
)
from app.evaluation.runner import EvaluationRunner
from app.repositories.evaluation_store import LocalEvaluationRepository
from app.schemas.evaluation import (
    CaseDeltaSchema,
    CaseMetricsSchema,
    CaseResultSchema,
    ConvertToFAQRequest,
    ConvertToFAQResponse,
    DatasetCreateRequest,
    DatasetSchema,
    EvaluationRunSchema,
    RunCompareResponse,
    RunSummarySchema,
    TestCaseCreateSchema,
    UnansweredQuestionSchema,
)
from app.services.knowledge_service import KnowledgeService, get_knowledge_service


class EvaluationNotFoundError(Exception):
    """Raised when an evaluation dataset, run, or unanswered question is missing."""


class EvaluationService:
    """Coordinates evaluation datasets, runs, comparisons, and unanswered questions."""

    def __init__(
        self,
        settings: Settings | None = None,
        repository: LocalEvaluationRepository | None = None,
        knowledge_service: KnowledgeService | None = None,
        prompt_manager: PromptManager | None = None,
        provider: AIProvider | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.repository = repository or LocalEvaluationRepository(
            self.settings.evaluation_store_path
        )
        self.knowledge_service = knowledge_service or get_knowledge_service()
        self.prompt_manager = prompt_manager or PromptManager(
            store_path=self.settings.prompts_store_path
        )
        self.provider = provider or MockAIProvider()

    def create_dataset(self, payload: DatasetCreateRequest) -> DatasetSchema:
        """Create and persist a new evaluation dataset."""
        ds_id = f"ds-{uuid.uuid4().hex[:10]}"
        cases = [
            EvaluationTestCase(
                test_id=c.test_id,
                user_question=c.user_question,
                expected_behavior=c.expected_behavior,
                relevant_source=c.relevant_source,
                category=c.category,
                expected_keywords=c.expected_keywords,
                expect_grounded=c.expect_grounded,
                follow_up_turns=c.follow_up_turns,
            )
            for c in payload.test_cases
        ]
        dataset = EvaluationDataset(
            dataset_id=ds_id,
            name=payload.name.strip(),
            description=payload.description.strip(),
            test_cases=cases,
            created_at=datetime.now(timezone.utc),
        )
        self.repository.save_dataset(dataset)
        return self._to_dataset_schema(dataset)

    def list_datasets(self) -> List[DatasetSchema]:
        return [self._to_dataset_schema(ds) for ds in self.repository.list_datasets()]

    def list_test_cases(
        self,
        dataset_id: Optional[str] = None,
        category: Optional[str] = None,
    ) -> List[TestCaseCreateSchema]:
        datasets = (
            [self._get_dataset_or_raise(dataset_id)]
            if dataset_id
            else self.repository.list_datasets()
        )
        cases: List[TestCaseCreateSchema] = []
        for ds in datasets:
            for c in ds.test_cases:
                if category and c.category != category:
                    continue
                cases.append(
                    TestCaseCreateSchema(
                        test_id=c.test_id,
                        user_question=c.user_question,
                        expected_behavior=c.expected_behavior,
                        relevant_source=c.relevant_source,
                        category=c.category,  # type: ignore[arg-type]
                        expected_keywords=c.expected_keywords,
                        expect_grounded=c.expect_grounded,
                        follow_up_turns=c.follow_up_turns,
                    )
                )
        return cases

    async def run_evaluation(self, dataset_id: str) -> EvaluationRunSchema:
        """Execute an evaluation dataset and persist the run report."""
        dataset = self._get_dataset_or_raise(dataset_id)
        runner = EvaluationRunner(
            provider=self.provider,
            prompt_manager=self.prompt_manager,
            knowledge_retriever=self.knowledge_service.retriever,
            retrieval_top_k=self.settings.retrieval_top_k,
            retrieval_min_score=self.settings.retrieval_min_score,
        )
        run = await runner.run_dataset(dataset)
        self.repository.save_run(run)
        return self._to_run_schema(run, include_results=True)

    def list_runs(self) -> List[EvaluationRunSchema]:
        return [
            self._to_run_schema(r, include_results=False)
            for r in self.repository.list_runs()
        ]

    def get_run(self, run_id: str) -> EvaluationRunSchema:
        run = self.repository.get_run(run_id)
        if run is None:
            raise EvaluationNotFoundError(f"Evaluation run '{run_id}' not found.")
        return self._to_run_schema(run, include_results=True)

    def compare_runs(
        self, baseline_run_id: str, candidate_run_id: str
    ) -> RunCompareResponse:
        """Compare two evaluation runs for regressions and improvements."""
        base = self.repository.get_run(baseline_run_id)
        cand = self.repository.get_run(candidate_run_id)
        if base is None:
            raise EvaluationNotFoundError(f"Baseline run '{baseline_run_id}' not found.")
        if cand is None:
            raise EvaluationNotFoundError(f"Candidate run '{candidate_run_id}' not found.")

        base_map = {r.test_id: r for r in base.results}
        cand_map = {r.test_id: r for r in cand.results}
        regressions: List[CaseDeltaSchema] = []
        improvements: List[CaseDeltaSchema] = []

        for tid, b_res in base_map.items():
            c_res = cand_map.get(tid)
            if c_res is None:
                continue
            if b_res.passed and not c_res.passed:
                regressions.append(
                    CaseDeltaSchema(
                        test_id=tid,
                        baseline_passed=True,
                        candidate_passed=False,
                        status="regressed",
                    )
                )
            elif not b_res.passed and c_res.passed:
                improvements.append(
                    CaseDeltaSchema(
                        test_id=tid,
                        baseline_passed=False,
                        candidate_passed=True,
                        status="improved",
                    )
                )

        return RunCompareResponse(
            success=True,
            baseline_run_id=baseline_run_id,
            candidate_run_id=candidate_run_id,
            pass_rate_delta=round(cand.summary.pass_rate - base.summary.pass_rate, 4),
            accuracy_heuristic_delta=round(
                cand.summary.avg_answer_correctness_heuristic
                - base.summary.avg_answer_correctness_heuristic,
                4,
            ),
            retrieval_relevance_delta=round(
                cand.summary.avg_retrieval_relevance_heuristic
                - base.summary.avg_retrieval_relevance_heuristic,
                4,
            ),
            latency_ms_delta=round(
                cand.summary.avg_latency_ms - base.summary.avg_latency_ms, 2
            ),
            regressions=regressions,
            improvements=improvements,
        )

    def record_unanswered(
        self,
        question: str,
        session_id: str,
        retrieved_sources: List[Dict[str, Any]] | None = None,
        reason: str = "No published knowledge matched retrieval threshold.",
    ) -> UnansweredQuestion:
        """Record an ungrounded fallback question for admin review."""
        item = UnansweredQuestion(
            question_id=f"uq-{uuid.uuid4().hex[:10]}",
            question=question.strip(),
            session_id=session_id.strip(),
            timestamp=datetime.now(timezone.utc),
            retrieved_sources=retrieved_sources or [],
            reason_for_fallback=reason,
            status="open",
        )
        self.repository.save_unanswered(item)
        return item

    def list_unanswered(self) -> List[UnansweredQuestionSchema]:
        return [
            UnansweredQuestionSchema(
                question_id=u.question_id,
                question=u.question,
                session_id=u.session_id,
                timestamp=u.timestamp,
                retrieved_sources=u.retrieved_sources,
                reason_for_fallback=u.reason_for_fallback,
                status=u.status,
                converted_faq_id=u.converted_faq_id,
            )
            for u in self.repository.list_unanswered()
        ]

    def convert_unanswered_to_faq(
        self, question_id: str, payload: ConvertToFAQRequest
    ) -> ConvertToFAQResponse:
        """Convert an unanswered question into a Knowledge Base FAQ."""
        item = self.repository.get_unanswered(question_id)
        if item is None:
            raise EvaluationNotFoundError(
                f"Unanswered question '{question_id}' not found."
            )

        faq = self.knowledge_service.create_faq(
            question=item.question,
            answer=payload.answer,
            category=payload.category,
            tags=payload.tags,
            is_published=payload.is_published,
        )
        item.status = "converted"
        item.converted_faq_id = faq.faq_id
        self.repository.save_unanswered(item)

        return ConvertToFAQResponse(
            success=True,
            question_id=item.question_id,
            faq_id=faq.faq_id,
            message="Unanswered question converted into FAQ.",
        )

    def _get_dataset_or_raise(self, dataset_id: str) -> EvaluationDataset:
        ds = self.repository.get_dataset(dataset_id)
        if ds is None:
            raise EvaluationNotFoundError(f"Evaluation dataset '{dataset_id}' not found.")
        return ds

    def _to_dataset_schema(self, ds: EvaluationDataset) -> DatasetSchema:
        return DatasetSchema(
            dataset_id=ds.dataset_id,
            name=ds.name,
            description=ds.description,
            test_case_count=len(ds.test_cases),
            test_cases=[
                TestCaseCreateSchema(
                    test_id=c.test_id,
                    user_question=c.user_question,
                    expected_behavior=c.expected_behavior,
                    relevant_source=c.relevant_source,
                    category=c.category,
                    expected_keywords=c.expected_keywords,
                    expect_grounded=c.expect_grounded,
                    follow_up_turns=c.follow_up_turns,
                )
                for c in ds.test_cases
            ],
            created_at=ds.created_at,
        )

    def _to_run_schema(
        self, run: EvaluationRun, include_results: bool
    ) -> EvaluationRunSchema:
        return EvaluationRunSchema(
            run_id=run.run_id,
            dataset_id=run.dataset_id,
            dataset_name=run.dataset_name,
            provider=run.provider,
            summary=RunSummarySchema(**run.summary.__dict__),
            created_at=run.created_at,
            results=[
                CaseResultSchema(
                    test_id=c.test_id,
                    category=c.category,
                    user_question=c.user_question,
                    expected_behavior=c.expected_behavior,
                    actual_response=c.actual_response,
                    passed=c.passed,
                    grounded=c.grounded,
                    retrieved_sources=c.retrieved_sources,
                    metrics=CaseMetricsSchema(**c.metrics.__dict__),
                    failure_reason=c.failure_reason,
                )
                for c in (run.results if include_results else [])
            ],
        )


@lru_cache
def get_evaluation_service() -> EvaluationService:
    """Return shared EvaluationService instance for the configured storage backend."""
    from app.repositories import factory

    settings = get_settings()
    return EvaluationService(
        settings=settings,
        repository=factory.evaluation_repository(settings),  # type: ignore[arg-type]
        prompt_manager=PromptManager(prompt_repo=factory.prompt_repository(settings)),
    )
