"""RAG pipeline stage-level performance and quality telemetry (no document content stored)."""

import threading
from collections import deque
from typing import Any, Deque, Dict


class RAGMetricsTracker:
    """Tracks per-stage RAG latencies, context sizes, and fallback/failure rates."""

    def __init__(self, max_samples: int = 500) -> None:
        self._lock = threading.Lock()
        self._query_count = 0
        self._insufficient_evidence_count = 0
        self._empty_retrieval_count = 0
        self._reranker_fallback_count = 0
        self._embedding_failure_count = 0
        self._total_chunks = 0
        self._total_context_chars = 0
        self._total_confidence = 0.0
        self._stage_totals_ms: Dict[str, float] = {
            "query_processing_ms": 0.0,
            "retrieval_ms": 0.0,
            "context_build_ms": 0.0,
            "grounding_ms": 0.0,
            "total_ms": 0.0,
        }
        self._total_latencies: Deque[float] = deque(maxlen=max_samples)

    def record(
        self,
        query_processing_ms: float,
        retrieval_ms: float,
        context_build_ms: float,
        grounding_ms: float,
        total_ms: float,
        retrieved_chunk_count: int,
        final_context_chars: int,
        is_grounded: bool,
        evidence_coverage: float,
        reranker_fallback: bool = False,
        embedding_failed: bool = False,
    ) -> None:
        with self._lock:
            self._query_count += 1
            if not is_grounded:
                self._insufficient_evidence_count += 1
            if retrieved_chunk_count == 0:
                self._empty_retrieval_count += 1
            if reranker_fallback:
                self._reranker_fallback_count += 1
            if embedding_failed:
                self._embedding_failure_count += 1

            self._total_chunks += retrieved_chunk_count
            self._total_context_chars += final_context_chars
            self._total_confidence += evidence_coverage
            self._stage_totals_ms["query_processing_ms"] += max(0.0, query_processing_ms)
            self._stage_totals_ms["retrieval_ms"] += max(0.0, retrieval_ms)
            self._stage_totals_ms["context_build_ms"] += max(0.0, context_build_ms)
            self._stage_totals_ms["grounding_ms"] += max(0.0, grounding_ms)
            self._stage_totals_ms["total_ms"] += max(0.0, total_ms)
            self._total_latencies.append(max(0.0, total_ms))

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            n = self._query_count
            return {
                "query_count": n,
                "avg_retrieved_chunks": round(self._total_chunks / n, 2) if n else 0.0,
                "avg_context_chars": round(self._total_context_chars / n, 2) if n else 0.0,
                "avg_evidence_coverage": round(self._total_confidence / n, 4) if n else 0.0,
                "insufficient_evidence_rate": round(self._insufficient_evidence_count / n, 4) if n else 0.0,
                "empty_retrieval_rate": round(self._empty_retrieval_count / n, 4) if n else 0.0,
                "reranker_fallback_rate": round(self._reranker_fallback_count / n, 4) if n else 0.0,
                "embedding_failure_count": self._embedding_failure_count,
                "avg_stage_latency_ms": {
                    k: round(v / n, 2) if n else 0.0 for k, v in self._stage_totals_ms.items()
                },
            }
