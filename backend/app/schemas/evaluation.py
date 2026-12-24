"""Pydantic schemas for AI Evaluation and Quality Monitoring endpoints."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

EvalCategory = Literal[
    "faq",
    "business_info",
    "knowledge_retrieval",
    "missing_info",
    "multi_turn",
    "ambiguous",
    "out_of_scope",
]


class TestCaseCreateSchema(BaseModel):
    """Input schema for a single evaluation test case."""

    test_id: str = Field(..., min_length=1, max_length=64)
    user_question: str = Field(..., min_length=1, max_length=1000)
    expected_behavior: str = Field(..., min_length=1, max_length=1000)
    relevant_source: str = Field(default="none", max_length=200)
    category: EvalCategory
    expected_keywords: List[str] = Field(default_factory=list)
    expect_grounded: bool = True
    follow_up_turns: List[str] = Field(default_factory=list)

    @field_validator("test_id", "user_question", "expected_behavior")
    @classmethod
    def not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty or whitespace only.")
        return cleaned


class DatasetCreateRequest(BaseModel):
    """Request schema for POST /api/v1/evaluation/datasets."""

    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=1000)
    test_cases: List[TestCaseCreateSchema] = Field(..., min_length=1)


class DatasetSchema(BaseModel):
    """Public dataset representation."""

    dataset_id: str
    name: str
    description: str
    test_case_count: int
    test_cases: List[TestCaseCreateSchema]
    created_at: datetime


class DatasetCreateResponse(BaseModel):
    success: bool
    dataset: DatasetSchema


class DatasetListResponse(BaseModel):
    success: bool
    count: int
    datasets: List[DatasetSchema]


class TestCaseListResponse(BaseModel):
    success: bool
    count: int
    test_cases: List[TestCaseCreateSchema]


class RunEvaluationRequest(BaseModel):
    """Request schema for POST /api/v1/evaluation/runs."""

    dataset_id: str = Field(default="default-diya-eval-v1", min_length=1)


class CaseMetricsSchema(BaseModel):
    answer_correctness_heuristic: float
    retrieval_relevance_heuristic: float
    source_grounding_heuristic: float
    context_retention_heuristic: float
    fallback_correctness_heuristic: float
    response_latency_ms: float
    had_error: bool
    human_reviewed: bool
    human_score: Optional[float] = None
    human_notes: str = ""


class CaseResultSchema(BaseModel):
    test_id: str
    category: str
    user_question: str
    expected_behavior: str
    actual_response: str
    passed: bool
    grounded: bool
    retrieved_sources: List[Dict[str, Any]]
    metrics: CaseMetricsSchema
    failure_reason: str = ""


class RunSummarySchema(BaseModel):
    total_cases: int
    passed_cases: int
    failed_cases: int
    pass_rate: float
    avg_answer_correctness_heuristic: float
    avg_retrieval_relevance_heuristic: float
    avg_source_grounding_heuristic: float
    avg_latency_ms: float
    error_rate: float


class EvaluationRunSchema(BaseModel):
    run_id: str
    dataset_id: str
    dataset_name: str
    provider: str
    summary: RunSummarySchema
    created_at: datetime
    results: List[CaseResultSchema] = Field(default_factory=list)


class EvaluationRunResponse(BaseModel):
    success: bool
    run: EvaluationRunSchema


class EvaluationRunListResponse(BaseModel):
    success: bool
    count: int
    runs: List[EvaluationRunSchema]


class RunCompareRequest(BaseModel):
    baseline_run_id: str = Field(..., min_length=1)
    candidate_run_id: str = Field(..., min_length=1)


class CaseDeltaSchema(BaseModel):
    test_id: str
    baseline_passed: bool
    candidate_passed: bool
    status: Literal["unchanged_pass", "unchanged_fail", "improved", "regressed"]


class RunCompareResponse(BaseModel):
    success: bool
    baseline_run_id: str
    candidate_run_id: str
    pass_rate_delta: float
    accuracy_heuristic_delta: float
    retrieval_relevance_delta: float
    latency_ms_delta: float
    regressions: List[CaseDeltaSchema]
    improvements: List[CaseDeltaSchema]


class UnansweredQuestionSchema(BaseModel):
    question_id: str
    question: str
    session_id: str
    timestamp: datetime
    retrieved_sources: List[Dict[str, Any]]
    reason_for_fallback: str
    status: str
    converted_faq_id: Optional[str] = None


class UnansweredListResponse(BaseModel):
    success: bool
    count: int
    questions: List[UnansweredQuestionSchema]


class ConvertToFAQRequest(BaseModel):
    answer: str = Field(..., min_length=1, max_length=4000)
    category: str = Field(default="general", min_length=1, max_length=64)
    tags: List[str] = Field(default_factory=list)
    is_published: bool = True

    @field_validator("answer", "category")
    @classmethod
    def not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty or whitespace only.")
        return cleaned


class ConvertToFAQResponse(BaseModel):
    success: bool
    question_id: str
    faq_id: str
    message: str
