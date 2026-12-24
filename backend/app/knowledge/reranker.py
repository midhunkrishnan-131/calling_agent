"""Optional cross-encoder reranker with lazy loading and safe fallback."""

from abc import ABC, abstractmethod
from typing import Any, List, Optional

from app.core.logging import get_logger
from app.knowledge.models import RetrievedChunk

logger = get_logger("diya.knowledge.reranker")


class RerankerUnavailableError(Exception):
    """Raised when a neural reranker model cannot be loaded."""


class Reranker(ABC):
    """Abstract interface for reranking candidate RetrievedChunks."""

    @abstractmethod
    def rerank(
        self, query: str, candidates: List[RetrievedChunk], top_k: int
    ) -> List[RetrievedChunk]:
        """Rerank candidates for the query and return top_k."""


class CrossEncoderReranker(Reranker):
    """Lightweight CrossEncoder reranker (optional, offline-safe)."""

    def __init__(
        self,
        model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
        device: str = "cpu",
        allow_download: bool = False,
    ) -> None:
        self.model_name = model_name
        self.device = device
        self.allow_download = allow_download
        self._model: Optional[Any] = None

    def _load_model(self) -> Any:
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as exc:
            raise RerankerUnavailableError(
                "sentence-transformers CrossEncoder is not installed."
            ) from exc

        try:
            self._model = CrossEncoder(
                self.model_name,
                device=self.device,
                local_files_only=not self.allow_download,
            )
            return self._model
        except Exception as exc:
            raise RerankerUnavailableError(
                f"Failed to load reranker model '{self.model_name}': {type(exc).__name__}"
            ) from exc

    def rerank(
        self, query: str, candidates: List[RetrievedChunk], top_k: int
    ) -> List[RetrievedChunk]:
        if not candidates or top_k < 1:
            return []
        model = self._load_model()
        pairs = [(query, c.content) for c in candidates]
        raw_scores = model.predict(pairs, show_progress_bar=False)

        reranked: List[RetrievedChunk] = []
        for cand, raw_score in zip(candidates, raw_scores):
            # Sigmoid-normalize logit to (0, 1)
            import math

            prob = 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, float(raw_score)))))
            reranked.append(
                RetrievedChunk(
                    chunk_id=cand.chunk_id,
                    document_id=cand.document_id,
                    content=cand.content,
                    score=round(prob, 4),
                    retrieval_mode=f"{cand.retrieval_mode}+rerank",
                    metadata=dict(cand.metadata),
                )
            )
        reranked.sort(key=lambda r: (-r.score, r.chunk_id))
        return reranked[:top_k]


class SafeFallbackReranker(Reranker):
    """Wraps a Reranker and falls back to original RRF order if unavailable."""

    def __init__(self, primary: Reranker) -> None:
        self._primary = primary
        self.used_fallback: bool = False
        self.fallback_reason: str = ""

    def rerank(
        self, query: str, candidates: List[RetrievedChunk], top_k: int
    ) -> List[RetrievedChunk]:
        if self.used_fallback:
            return candidates[:top_k]
        try:
            return self._primary.rerank(query, candidates, top_k)
        except RerankerUnavailableError as exc:
            self.used_fallback = True
            self.fallback_reason = str(exc)
            logger.warning(f"Reranker unavailable; using retrieval order: {exc}")
            return candidates[:top_k]
