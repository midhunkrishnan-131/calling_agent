"""Domain models for AI evaluation datasets, metrics, runs, and unanswered questions."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

EvaluationCategory = Literal[
    "faq",
    "business_info",
    "knowledge_retrieval",
    "missing_info",
    "multi_turn",
    "ambiguous",
    "out_of_scope",
]


@dataclass
class EvaluationTestCase:
    """Single evaluation test case."""

    test_id: str
    user_question: str
    expected_behavior: str
    relevant_source: str
    category: EvaluationCategory
    expected_keywords: List[str] = field(default_factory=list)
    expect_grounded: bool = True
    follow_up_turns: List[str] = field(default_factory=list)


@dataclass
class EvaluationDataset:
    """Named collection of evaluation test cases."""

    dataset_id: str
    name: str
    description: str
    test_cases: List[EvaluationTestCase] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class CaseMetricScores:
    """Heuristic vs human-reviewed evaluation metrics for a single test case.

    Heuristic scores are automated approximations and are explicitly separated
    from human-reviewed scores.
    """

    answer_correctness_heuristic: float
    retrieval_relevance_heuristic: float
    source_grounding_heuristic: float
    context_retention_heuristic: float
    fallback_correctness_heuristic: float
    response_latency_ms: float
    had_error: bool = False
    human_reviewed: bool = False
    human_score: Optional[float] = None
    human_notes: str = ""


@dataclass
class CaseEvaluationResult:
    """Captured execution result for one EvaluationTestCase."""

    test_id: str
    category: str
    user_question: str
    expected_behavior: str
    actual_response: str
    passed: bool
    grounded: bool
    retrieved_sources: List[Dict[str, Any]] = field(default_factory=list)
    metrics: CaseMetricScores = field(
        default_factory=lambda: CaseMetricScores(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    )
    failure_reason: str = ""


@dataclass
class EvaluationRunSummary:
    """Aggregated metrics for an EvaluationRun."""

    total_cases: int
    passed_cases: int
    failed_cases: int
    pass_rate: float
    avg_answer_correctness_heuristic: float
    avg_retrieval_relevance_heuristic: float
    avg_source_grounding_heuristic: float
    avg_latency_ms: float
    error_rate: float


@dataclass
class EvaluationRun:
    """Complete record of one evaluation execution."""

    run_id: str
    dataset_id: str
    dataset_name: str
    provider: str
    summary: EvaluationRunSummary
    results: List[CaseEvaluationResult] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class UnansweredQuestion:
    """Tracked question that triggered a missing-knowledge fallback."""

    question_id: str
    question: str
    session_id: str
    timestamp: datetime
    retrieved_sources: List[Dict[str, Any]] = field(default_factory=list)
    reason_for_fallback: str = "No published knowledge matched retrieval threshold."
    status: Literal["open", "converted", "dismissed"] = "open"
    converted_faq_id: Optional[str] = None
