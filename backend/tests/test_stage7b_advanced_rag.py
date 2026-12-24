"""Stage 7B tests: QueryProcessor, RRF, Reranker fallback, ContextBuilder, Grounding, and failures."""

import asyncio
from pathlib import Path

import pytest

from app.ai.context_manager import ContextManager
from app.ai.engine import ConversationEngine
from app.ai.mock_provider import MockAIProvider
from app.ai.prompt_manager import PromptManager
from app.core.config import Settings
from app.knowledge.context_builder import ContextBuilder
from app.knowledge.embeddings import (
    EmbeddingModelUnavailableError,
    HashingEmbeddingProvider,
    NeuralEmbeddingProvider,
)
from app.knowledge.grounding import assess_grounding
from app.knowledge.models import KnowledgeChunk, KnowledgeDocument, RetrievedChunk
from app.knowledge.query_processor import RuleBasedQueryProcessor
from app.knowledge.reranker import (
    CrossEncoderReranker,
    Reranker,
    RerankerUnavailableError,
    SafeFallbackReranker,
)
from app.knowledge.retriever import KnowledgeRetriever
from app.repositories.sqlite_db import SQLiteDatabase
from app.repositories.sqlite_repositories import SQLiteKnowledgeRepository
from app.services.knowledge_service import DuplicateDocumentError, KnowledgeService


def test_query_processor_follow_up_and_intent() -> None:
    qp = RuleBasedQueryProcessor()
    greet = qp.process("  Hello Diya!  ")
    assert greet.intent == "greeting"

    follow = qp.process("Tell me more about that", recent_user_messages=["What is the Enterprise SLA?"])
    assert follow.intent == "follow_up"
    assert follow.is_follow_up is True
    assert "Enterprise SLA" in follow.search_query


def test_context_builder_dedup_merge_and_limit() -> None:
    chunks = [
        RetrievedChunk("d1::chunk-0", "d1", "First paragraph.", 0.9, "rrf", {"chunk_index": 0, "title": "Doc1"}),
        RetrievedChunk("d1::chunk-1", "d1", "Second paragraph.", 0.85, "rrf", {"chunk_index": 1, "title": "Doc1"}),
        RetrievedChunk("d2::chunk-0", "d2", "First paragraph.", 0.7, "rrf", {"chunk_index": 0, "title": "Doc2"}),
    ]
    builder = ContextBuilder(max_context_chars=200)
    built = builder.build(chunks)
    assert built.deduplicated_count == 1
    assert built.merged_count == 1
    assert len(built.selected_chunks) == 1
    assert "First paragraph. Second paragraph." in built.context_text


def test_grounding_distinguishes_similarity_from_evidence_coverage() -> None:
    weak = [RetrievedChunk("c1", "d1", "Generic company welcome note.", 0.45, "hybrid", {})]
    verdict = assess_grounding(
        query="What is your nuclear submarine warranty?",
        selected_chunks=weak,
        min_retrieval_score=0.40,
        min_evidence_coverage=0.25,
    )
    assert verdict.is_grounded is False

    strong = [RetrievedChunk("c2", "d1", "Enterprise SLA guarantees 99.9% uptime.", 0.85, "hybrid", {})]
    ok = assess_grounding(query="Enterprise SLA uptime", selected_chunks=strong)
    assert ok.is_grounded is True
    assert ok.confidence_level == "high"
    assert ok.evidence_coverage == 1.0


@pytest.mark.anyio
async def test_stage7b_failure_scenarios(tmp_path: Path) -> None:
    db_path = tmp_path / "s7b.db"
    settings = Settings(sqlite_db_path=str(db_path))
    db = SQLiteDatabase(db_path)
    repo = SQLiteKnowledgeRepository(db)
    svc = KnowledgeService(settings=settings, repository=repo)

    # 1. Empty knowledge base -> controlled fallback
    engine = ConversationEngine(
        provider=MockAIProvider(),
        prompt_manager=PromptManager(),
        context_manager=ContextManager(),
        knowledge_retriever=svc.retriever,
    )
    empty_res = await engine.process_message("s-empty", "What is your refund policy?")
    assert empty_res.grounded is False

    # 2. Duplicate documents rejected
    svc.ingest_file("a.txt", b"Unique policy text.", title="Policy A")
    with pytest.raises(DuplicateDocumentError):
        svc.ingest_file("b.txt", b"Unique policy text.", title="Policy B")

    # 3. Irrelevant & conflicting documents + long question
    svc.create_faq("What is the refund window?", "Refunds are allowed within 14 days.", "billing")
    svc.create_faq("What is the legacy refund window?", "Legacy plans had a 7-day refund window.", "billing")
    long_q = "What is the refund window? " + ("extra context " * 80)
    long_res = await engine.process_message("s-long", long_q)
    assert long_res.grounded is True

    # 4. Follow-up question retains context
    await engine.process_message("s-follow", "What is the refund window?")
    follow_res = await engine.process_message("s-follow", "Tell me more about that")
    assert follow_res.grounded is True

    # 5. RRF mode works
    rrf_hits = svc.retriever.search("refund window", top_k=3, mode="rrf")
    assert len(rrf_hits) >= 1
    assert rrf_hits[0].retrieval_mode == "rrf"

    # 6. Reranker unavailable falls back gracefully
    bad_reranker = CrossEncoderReranker(model_name="nonexistent/reranker", allow_download=False)
    safe_reranker = SafeFallbackReranker(primary=bad_reranker)
    out = safe_reranker.rerank("refund", rrf_hits, top_k=2)
    assert safe_reranker.used_fallback is True
    assert len(out) >= 1

    # 7. Embedding dimension mismatch handled safely
    mismatch_doc = KnowledgeDocument(
        document_id="doc-mismatch",
        title="Mismatch Doc",
        source_name="m.txt",
        source_type="txt",
        content="Custom dimension mismatch check for Bengaluru office.",
        content_hash="mismatch-hash",
        file_size_bytes=50,
    )
    bad_chunk = KnowledgeChunk(
        chunk_id="doc-mismatch::chunk-0",
        document_id="doc-mismatch",
        chunk_index=0,
        content=mismatch_doc.content,
        metadata={"document_id": "doc-mismatch", "title": "Mismatch Doc", "is_published": True, "embedding_model": "old:8"},
        embedding=[0.1] * 8,
    )
    repo.save_document(mismatch_doc, [bad_chunk])
    m_res = svc.retriever.search("Bengaluru office", top_k=3, mode="semantic")
    assert len(m_res) >= 1

    # 8. Model unavailable raises EmbeddingModelUnavailableError
    with pytest.raises(EmbeddingModelUnavailableError):
        NeuralEmbeddingProvider(model_name="nonexistent/embedder", allow_download=False).embed_text("hi")

    # 9. Simulated retrieval timeout handled cleanly
    class TimeoutRetriever(KnowledgeRetriever):
        def search(self, *args, **kwargs):
            raise TimeoutError("Simulated retrieval timeout")

    t_engine = ConversationEngine(
        provider=MockAIProvider(),
        prompt_manager=PromptManager(),
        context_manager=ContextManager(),
        knowledge_retriever=TimeoutRetriever(repository=repo),
    )
    with pytest.raises(TimeoutError):
        await t_engine.process_message("s-to", "refund")
