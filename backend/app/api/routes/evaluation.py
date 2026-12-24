"""AI Evaluation and Quality Monitoring API v1 routes."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status

from app.auth.rbac import require_roles

from app.schemas.evaluation import (
    ConvertToFAQRequest,
    ConvertToFAQResponse,
    DatasetCreateRequest,
    DatasetCreateResponse,
    DatasetListResponse,
    EvaluationRunListResponse,
    EvaluationRunResponse,
    RunCompareRequest,
    RunCompareResponse,
    RunEvaluationRequest,
    TestCaseListResponse,
    UnansweredListResponse,
)
from app.services.evaluation_service import EvaluationService, get_evaluation_service

router = APIRouter(prefix="/api/v1/evaluation", tags=["evaluation"])


@router.post(
    "/datasets",
    response_model=DatasetCreateResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def create_dataset(
    payload: DatasetCreateRequest,
    service: EvaluationService = Depends(get_evaluation_service),
) -> DatasetCreateResponse:
    """Create a custom evaluation dataset."""
    ds = service.create_dataset(payload)
    return DatasetCreateResponse(success=True, dataset=ds)


@router.get(
    "/datasets",
    response_model=DatasetListResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def list_datasets(
    service: EvaluationService = Depends(get_evaluation_service),
) -> DatasetListResponse:
    """List all evaluation datasets."""
    datasets = service.list_datasets()
    return DatasetListResponse(
        success=True,
        count=len(datasets),
        datasets=datasets,
    )


@router.get(
    "/test-cases",
    response_model=TestCaseListResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def list_test_cases(
    dataset_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    service: EvaluationService = Depends(get_evaluation_service),
) -> TestCaseListResponse:
    """List evaluation test cases optionally filtered by dataset or category."""
    cases = service.list_test_cases(dataset_id=dataset_id, category=category)
    return TestCaseListResponse(
        success=True,
        count=len(cases),
        test_cases=cases,
    )


@router.post(
    "/runs",
    response_model=EvaluationRunResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def run_evaluation(
    payload: RunEvaluationRequest,
    service: EvaluationService = Depends(get_evaluation_service),
) -> EvaluationRunResponse:
    """Execute an evaluation dataset and persist the run report."""
    run = await service.run_evaluation(payload.dataset_id)
    return EvaluationRunResponse(success=True, run=run)


@router.get(
    "/runs",
    response_model=EvaluationRunListResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def list_evaluation_runs(
    service: EvaluationService = Depends(get_evaluation_service),
) -> EvaluationRunListResponse:
    """List recent evaluation runs."""
    runs = service.list_runs()
    return EvaluationRunListResponse(
        success=True,
        count=len(runs),
        runs=runs,
    )


@router.post(
    "/runs/compare",
    response_model=RunCompareResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def compare_evaluation_runs(
    payload: RunCompareRequest,
    service: EvaluationService = Depends(get_evaluation_service),
) -> RunCompareResponse:
    """Compare two evaluation runs for regressions and improvements."""
    return service.compare_runs(
        baseline_run_id=payload.baseline_run_id,
        candidate_run_id=payload.candidate_run_id,
    )


@router.get(
    "/runs/{run_id}",
    response_model=EvaluationRunResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def get_evaluation_run(
    run_id: str,
    service: EvaluationService = Depends(get_evaluation_service),
) -> EvaluationRunResponse:
    """Retrieve detailed results for a specific evaluation run."""
    run = service.get_run(run_id)
    return EvaluationRunResponse(success=True, run=run)


@router.get(
    "/unanswered",
    response_model=UnansweredListResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def list_unanswered_questions(
    service: EvaluationService = Depends(get_evaluation_service),
) -> UnansweredListResponse:
    """List questions that triggered missing-knowledge fallbacks."""
    questions = service.list_unanswered()
    return UnansweredListResponse(
        success=True,
        count=len(questions),
        questions=questions,
    )


@router.post(
    "/unanswered/{question_id}/convert-to-faq",
    response_model=ConvertToFAQResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def convert_unanswered_to_faq(
    question_id: str,
    payload: ConvertToFAQRequest,
    service: EvaluationService = Depends(get_evaluation_service),
) -> ConvertToFAQResponse:
    """Convert an unanswered question into a Knowledge Base FAQ."""
    return service.convert_unanswered_to_faq(question_id=question_id, payload=payload)
