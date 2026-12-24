"""Grounding assessment separating retrieval similarity from answer evidence coverage."""

import re
from dataclasses import dataclass
from typing import List, Literal

from app.knowledge.models import RetrievedChunk

ConfidenceLevel = Literal["high", "medium", "low", "insufficient"]

_STOP = {
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "does", "for", "from",
    "how", "i", "in", "is", "it", "of", "on", "or", "the", "to", "what",
    "when", "where", "which", "who", "with", "you", "your", "can", "my",
}


@dataclass(frozen=True)
class GroundingAssessment:
    """Explicit grounding and evidence-coverage verdict."""

    is_grounded: bool
    confidence_level: ConfidenceLevel
    evidence_coverage: float
    top_retrieval_score: float
    reason: str


def assess_grounding(
    query: str,
    selected_chunks: List[RetrievedChunk],
    min_retrieval_score: float = 0.40,
    min_evidence_coverage: float = 0.25,
) -> GroundingAssessment:
    """Verify both retrieval relevance AND query term evidence coverage."""
    if not selected_chunks:
        return GroundingAssessment(
            is_grounded=False,
            confidence_level="insufficient",
            evidence_coverage=0.0,
            top_retrieval_score=0.0,
            reason="No knowledge chunks met retrieval threshold.",
        )

    top_score = max(c.score for c in selected_chunks)
    q_tokens = [
        t
        for t in re.findall(r"[a-z0-9\u0d00-\u0d7f]+", query.lower())
        if t not in _STOP and len(t) > 1
    ]
    if not q_tokens:
        q_tokens = re.findall(r"[a-z0-9\u0d00-\u0d7f]+", query.lower())

    combined_evidence = " ".join(c.content.lower() for c in selected_chunks)
    ev_tokens = set(re.findall(r"[a-z0-9\u0d00-\u0d7f]+", combined_evidence))

    if q_tokens:
        matched = sum(1 for t in set(q_tokens) if t in ev_tokens)
        coverage = round(matched / len(set(q_tokens)), 4)
    else:
        coverage = 0.0

    # Grounded if retrieval score passes OR strong semantic match with adequate coverage
    if top_score < min_retrieval_score:
        return GroundingAssessment(
            is_grounded=False,
            confidence_level="insufficient",
            evidence_coverage=coverage,
            top_retrieval_score=top_score,
            reason="Top retrieval score below minimum relevance threshold.",
        )

    if top_score < 0.55 and coverage < min_evidence_coverage:
        return GroundingAssessment(
            is_grounded=False,
            confidence_level="low",
            evidence_coverage=coverage,
            top_retrieval_score=top_score,
            reason="Retrieved evidence has insufficient term coverage for the question.",
        )

    if top_score >= 0.75 and coverage >= 0.5:
        level: ConfidenceLevel = "high"
    elif top_score >= 0.50 and coverage >= 0.30:
        level = "medium"
    else:
        level = "low"

    return GroundingAssessment(
        is_grounded=True,
        confidence_level=level,
        evidence_coverage=coverage,
        top_retrieval_score=top_score,
        reason="Retrieved evidence supports a grounded response.",
    )
