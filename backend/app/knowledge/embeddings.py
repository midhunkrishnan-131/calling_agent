"""Configurable embedding provider interface, hashing fallback, and neural provider."""

import hashlib
import math
import re
from abc import ABC, abstractmethod
from collections import Counter
from typing import Any, List, Optional

from app.core.logging import get_logger

logger = get_logger("diya.knowledge.embeddings")


class EmbeddingModelUnavailableError(Exception):
    """Raised when a configured neural embedding model cannot be loaded."""


class EmbeddingProvider(ABC):
    """Abstract interface for text embedding generation."""

    provider_name: str = "abstract"
    model_id: str = "abstract:0"
    dimensions: int = 128

    @abstractmethod
    def embed_text(self, text: str) -> List[float]:
        """Convert a single text string into a normalized numeric vector."""

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Convert a batch of texts into normalized vectors."""
        return [self.embed_text(t) for t in texts]


class HashingEmbeddingProvider(EmbeddingProvider):
    """Lightweight local deterministic vector embedding using weighted feature hashing.

    Always available offline with zero external model files.
    """

    provider_name: str = "local-hashing-v2"

    def __init__(self, dimensions: int = 256) -> None:
        self.dimensions = dimensions
        self.model_id = f"local-hashing-v2:{dimensions}"

    def embed_text(self, text: str) -> List[float]:
        vector = [0.0] * self.dimensions
        normalized = text.lower().strip()
        if not normalized:
            return vector

        words = re.findall(r"[a-z0-9]+", normalized)
        features: List[str] = list(words)
        for i in range(len(words) - 1):
            features.append(f"{words[i]}_{words[i + 1]}")
        for word in words:
            if len(word) >= 3:
                for i in range(len(word) - 2):
                    features.append(word[i : i + 3])

        counts = Counter(features)
        for feat, freq in counts.items():
            weight = 1.0 + math.log(freq)
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % self.dimensions
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vector[idx] += sign * weight

        norm = math.sqrt(sum(v * v for v in vector))
        if norm == 0.0:
            return vector
        return [round(v / norm, 6) for v in vector]


class NeuralEmbeddingProvider(EmbeddingProvider):
    """Sentence-Transformer neural embedding provider with lazy loading and validation."""

    provider_name: str = "sentence-transformers"

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        batch_size: int = 32,
        device: str = "cpu",
        allow_download: bool = False,
        expected_dimensions: int = 384,
    ) -> None:
        self.model_name = model_name
        self.batch_size = max(1, batch_size)
        self.device = device
        self.allow_download = allow_download
        self.dimensions = expected_dimensions
        self.model_id = f"{model_name}:{expected_dimensions}"
        self._model: Optional[Any] = None

    def _load_model(self) -> Any:
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise EmbeddingModelUnavailableError(
                "sentence-transformers package is not installed."
            ) from exc

        try:
            model = SentenceTransformer(
                self.model_name,
                device=self.device,
                local_files_only=not self.allow_download,
            )
            dim_fn = getattr(model, "get_embedding_dimension", None) or getattr(
                model, "get_sentence_embedding_dimension", None
            )
            dim = dim_fn() if callable(dim_fn) else None
            if isinstance(dim, int) and dim > 0:
                self.dimensions = dim
                self.model_id = f"{self.model_name}:{dim}"
            self._model = model
            logger.info(
                f"Loaded neural embedding model '{self.model_name}' (dim={self.dimensions}, device={self.device})"
            )
            return self._model
        except Exception as exc:
            raise EmbeddingModelUnavailableError(
                f"Failed to load neural embedding model '{self.model_name}' "
                f"(allow_download={self.allow_download}): {type(exc).__name__}"
            ) from exc

    def _validate_vector(self, raw_vec: Any) -> List[float]:
        vec = [round(float(x), 6) for x in raw_vec]
        if len(vec) != self.dimensions:
            raise EmbeddingModelUnavailableError(
                f"Embedding dimension mismatch: expected {self.dimensions}, got {len(vec)}."
            )
        return vec

    def embed_text(self, text: str) -> List[float]:
        cleaned = text.strip()
        if not cleaned:
            return [0.0] * self.dimensions
        model = self._load_model()
        encoded = model.encode(
            cleaned,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return self._validate_vector(encoded)

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        model = self._load_model()
        cleaned = [t.strip() if t.strip() else " " for t in texts]
        encoded = model.encode(
            cleaned,
            batch_size=self.batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        results: List[List[float]] = []
        for orig, raw_vec in zip(texts, encoded):
            if not orig.strip():
                results.append([0.0] * self.dimensions)
            else:
                results.append(self._validate_vector(raw_vec))
        return results


class FallbackEmbeddingProvider(EmbeddingProvider):
    """Uses NeuralEmbeddingProvider when available; falls back to HashingEmbeddingProvider."""

    def __init__(
        self,
        primary: NeuralEmbeddingProvider,
        fallback: HashingEmbeddingProvider | None = None,
    ) -> None:
        self._primary = primary
        self._fallback = fallback or HashingEmbeddingProvider()
        self.using_fallback: bool = False
        self.fallback_reason: str = ""

    @property
    def active_provider(self) -> EmbeddingProvider:
        return self._fallback if self.using_fallback else self._primary

    @property
    def provider_name(self) -> str:  # type: ignore[override]
        return self.active_provider.provider_name

    @property
    def model_id(self) -> str:  # type: ignore[override]
        return self.active_provider.model_id

    @property
    def dimensions(self) -> int:  # type: ignore[override]
        return self.active_provider.dimensions

    def embed_text(self, text: str) -> List[float]:
        if not self.using_fallback:
            try:
                return self._primary.embed_text(text)
            except EmbeddingModelUnavailableError as exc:
                self.using_fallback = True
                self.fallback_reason = str(exc)
                logger.warning(
                    f"Neural embedding unavailable; falling back to hashing: {self.fallback_reason}"
                )
        return self._fallback.embed_text(text)

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        if not self.using_fallback:
            try:
                return self._primary.embed_batch(texts)
            except EmbeddingModelUnavailableError as exc:
                self.using_fallback = True
                self.fallback_reason = str(exc)
                logger.warning(
                    f"Neural embedding unavailable; falling back to hashing: {self.fallback_reason}"
                )
        return self._fallback.embed_batch(texts)


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Compute cosine similarity clamped to [0.0, 1.0] for normalized vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    return max(0.0, min(1.0, round(dot, 4)))
