"""Automated heuristic evaluation metric calculations.

All scores produced here are deterministic heuristics and are explicitly
separated from human-reviewed scores.
"""

from typing import Any, Dict, List

from app.evaluation.models import (
    CaseEvaluationResult,
    CaseMetricScores,
    EvaluationRunSummary,
    EvaluationTestCase,
)


def score_case(
    case: EvaluationTestCase,
    actual_response: str,
    grounded: bool,
    retrieved_sources: List[Dict[str, Any]],
    latency_ms: float,
    had_error: bool,
    turn_count: int = 1,
) -> tuple[bool, CaseMetricScores, str]:
    """Compute heuristic metrics and pass/fail status for a single test case."""
    if had_error:
        return (
            False,
            CaseMetricScores(
                answer_correctness_heuristic=0.0,
                retrieval_relevance_heuristic=0.0,
                source_grounding_heuristic=0.0,
                context_retention_heuristic=0.0,
                fallback_correctness_heuristic=0.0,
                response_latency_ms=round(latency_ms, 2),
                had_error=True,
            ),
            "Execution raised an error.",
        )

    lower_resp = actual_response.lower()

    # 1. Answer correctness heuristic (expected keyword coverage)
    if case.expected_keywords:
        matched = sum(1 for kw in case.expected_keywords if kw.lower() in lower_resp)
        answer_score = round(matched / len(case.expected_keywords), 4)
    else:
        answer_score = 1.0 if actual_response.strip() else 0.0

    # 2. Retrieval relevance heuristic
    if case.expect_grounded:
        if retrieved_sources:
            top_score = float(retrieved_sources[0].get("score", 0.0))
            source_match = any(
                case.relevant_source.lower() in str(s.get("title", "")).lower()
                for s in retrieved_sources
            )
            retrieval_score = round(min(1.0, (0.5 * top_score) + (0.5 if source_match else 0.0)), 4)
        else:
            retrieval_score = 0.0
    else:
        retrieval_score = 1.0 if not retrieved_sources else 0.5

    # 3. Source grounding heuristic
    grounding_score = 1.0 if grounded == case.expect_grounded else 0.0

    # 4. Context retention heuristic (meaningful for multi-turn)
    if case.follow_up_turns:
        context_score = 1.0 if turn_count >= (1 + len(case.follow_up_turns)) else 0.0
    else:
        context_score = 1.0

    # 5. Fallback correctness heuristic
    if not case.expect_grounded:
        fallback_ok = (not grounded) and (
            "no verified company knowledge" in lower_resp or "mock response" in lower_resp
        )
        fallback_score = 1.0 if fallback_ok else 0.0
    else:
        fallback_score = 1.0 if grounded else 0.0

    passed = (
        answer_score >= 0.5
        and grounding_score == 1.0
        and fallback_score == 1.0
    )
    failure_reason = ""
    if not passed:
        reasons = []
        if answer_score < 0.5:
            reasons.append("Expected keywords missing from response")
        if grounding_score < 1.0:
            reasons.append(
                f"Expected grounded={case.expect_grounded} but got grounded={grounded}"
            )
        if fallback_score < 1.0:
            reasons.append("Fallback behavior did not match expectation")
        failure_reason = "; ".join(reasons)

    return (
        passed,
        CaseMetricScores(
            answer_correctness_heuristic=answer_score,
            retrieval_relevance_heuristic=retrieval_score,
            source_grounding_heuristic=grounding_score,
            context_retention_heuristic=context_score,
            fallback_correctness_heuristic=fallback_score,
            response_latency_ms=round(latency_ms, 2),
            had_error=False,
        ),
        failure_reason,
    )


def summarize_results(results: List[CaseEvaluationResult]) -> EvaluationRunSummary:
    """Aggregate per-case results into an EvaluationRunSummary."""
    total = len(results)
    if total == 0:
        return EvaluationRunSummary(0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    passed = sum(1 for r in results if r.passed)
    failed = total - passed
    errors = sum(1 for r in results if r.metrics.had_error)

    return EvaluationRunSummary(
        total_cases=total,
        passed_cases=passed,
        failed_cases=failed,
        pass_rate=round(passed / total, 4),
        avg_answer_correctness_heuristic=round(
            sum(r.metrics.answer_correctness_heuristic for r in results) / total, 4
        ),
        avg_retrieval_relevance_heuristic=round(
            sum(r.metrics.retrieval_relevance_heuristic for r in results) / total, 4
        ),
        avg_source_grounding_heuristic=round(
            sum(r.metrics.source_grounding_heuristic for r in results) / total, 4
        ),
        avg_latency_ms=round(
            sum(r.metrics.response_latency_ms for r in results) / total, 2
        ),
        error_rate=round(errors / total, 4),
    )
