"""Tests for Stage 7A Neural Embedding Provider, Fallback, and Compatibility."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from app.core.config import Settings
from app.knowledge.embeddings import (
    EmbeddingModelUnavailableError,
    FallbackEmbeddingProvider,
    HashingEmbeddingProvider,
    NeuralEmbeddingProvider,
    cosine_similarity,
)
from app.repositories.sqlite_db import SQLiteDatabase
from app.repositories.sqlite_repositories import SQLiteKnowledgeRepository
from app.services.knowledge_service import KnowledgeService


def test_hashing_embedding_dimension_and_normalization() -> None:
    provider = HashingEmbeddingProvider(dimensions=256)
    vec = provider.embed_text("Diya AI neural embedding test")
    assert len(vec) == 256
    assert provider.model_id == "local-hashing-v2:256"
    norm_sq = sum(v * v for v in vec)
    assert abs(norm_sq - 1.0) < 0.01
    assert cosine_similarity(vec, vec) >= 0.99


def test_missing_neural_model_fails_gracefully_without_download() -> None:
    neural = NeuralEmbeddingProvider(
        model_name="nonexistent-org/nonexistent-model-xyz",
        allow_download=False,
    )
    with pytest.raises(EmbeddingModelUnavailableError):
        neural.embed_text("Hello world")


def test_fallback_provider_falls_back_to_hashing_honestly() -> None:
    neural = NeuralEmbeddingProvider(
        model_name="nonexistent-org/nonexistent-model-xyz",
        allow_download=False,
    )
    fb = FallbackEmbeddingProvider(primary=neural)
    vec = fb.embed_text("Fallback test query")
    assert fb.using_fallback is True
    assert fb.provider_name == "local-hashing-v2"
    assert fb.dimensions == 256
    assert len(vec) == 256

    batch = fb.embed_batch(["First text", "Second text"])
    assert len(batch) == 2
    assert len(batch[0]) == 256


def test_sqlite_stores_embedding_model_metadata_and_concurrent_retrieval(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "neural_meta.db"
    settings = Settings(sqlite_db_path=str(db_path), embedding_provider="hashing")
    db = SQLiteDatabase(db_path)
    svc = KnowledgeService(settings=settings, repository=SQLiteKnowledgeRepository(db))

    svc.create_faq(
        question="What are your support hours?",
        answer="Support operates 9 AM to 6 PM IST.",
        category="support",
    )
    chunks = svc.repository.list_chunks()
    assert len(chunks) == 1
    assert chunks[0].metadata["embedding_model"] == "local-hashing-v2:256"
    assert chunks[0].metadata["embedding_dimensions"] == 256

    with ThreadPoolExecutor(max_workers=4) as pool:
        results_list = list(
            pool.map(
                lambda _: svc.search("support hours", top_k=3, mode="hybrid"),
                range(8),
            )
        )
    assert all(len(r) == 1 for r in results_list)


def test_cached_minilm_neural_embeddings_and_paraphrase_similarity() -> None:
    neural = NeuralEmbeddingProvider(
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        allow_download=False,
    )
    try:
        vecs = neural.embed_batch(
            [
                "How much do I have to pay per month?",
                "Starter plan costs $49/month and Pro plan costs $149/month.",
                "What is the best recipe for chocolate cake?",
            ]
        )
    except EmbeddingModelUnavailableError:
        pytest.skip("all-MiniLM-L6-v2 not cached locally")
        return

    assert len(vecs) == 3
    assert len(vecs[0]) == 384
    in_domain_sim = cosine_similarity(vecs[0], vecs[1])
    ood_sim = cosine_similarity(vecs[0], vecs[2])
    assert in_domain_sim > ood_sim
    assert in_domain_sim > 0.40
