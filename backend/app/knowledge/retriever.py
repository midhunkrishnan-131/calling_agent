"""Modular retrieval engine supporting keyword/BM25, semantic, hybrid, RRF, and reranking."""

import math
import re
from collections import Counter
from difflib import SequenceMatcher
from typing import Dict, List, Literal, Optional

from app.knowledge.embeddings import (
    EmbeddingProvider,
    HashingEmbeddingProvider,
    cosine_similarity,
)
from app.knowledge.models import KnowledgeChunk, RetrievedChunk
from app.knowledge.reranker import Reranker
from app.repositories.knowledge_store import KnowledgeRepository

RetrievalMode = Literal["keyword", "semantic", "hybrid", "rrf"]

_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "does", "for", "from",
    "how", "i", "in", "is", "it", "of", "on", "or", "the", "to", "what",
    "when", "where", "which", "who", "with", "you", "your",
}


def _tokenize(text: str) -> List[str]:
    tokens = re.findall(r"[a-z0-9\u0d00-\u0d7f]+", text.lower())
    meaningful = [t for t in tokens if t not in _STOP_WORDS]
    return meaningful if meaningful else tokens


class KnowledgeRetriever:
    """Retrieves ranked KnowledgeChunks using BM25-style keyword, semantic, hybrid, or RRF."""

    def __init__(
        self,
        repository: KnowledgeRepository,
        embedding_provider: EmbeddingProvider | None = None,
        reranker: Reranker | None = None,
    ) -> None:
        self._repository = repository
        self._embedding_provider = embedding_provider or HashingEmbeddingProvider()
        self._reranker = reranker

    def _matches_filters(
        self,
        chunk: KnowledgeChunk,
        category: Optional[str],
        tags: Optional[List[str]],
        published_only: bool,
        source_type: Optional[str],
    ) -> bool:
        meta = chunk.metadata
        if published_only and not meta.get("is_published", True):
            return False
        if category and meta.get("category") != category:
            return False
        if source_type and meta.get("source_type") != source_type:
            return False
        if tags:
            chunk_tags = set(meta.get("tags", []))
            if not set(tags).issubset(chunk_tags):
                return False
        return True

    def _compute_idf(self, chunks: List[KnowledgeChunk]) -> Dict[str, float]:
        n_docs = len(chunks)
        if n_docs == 0:
            return {}
        df: Counter[str] = Counter()
        for ch in chunks:
            df.update(set(_tokenize(ch.content)))
        return {
            tok: math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5))
            for tok, freq in df.items()
        }

    def _keyword_score(
        self,
        query_tokens: List[str],
        content: str,
        idf: Optional[Dict[str, float]] = None,
    ) -> float:
        if not query_tokens:
            return 0.0
        doc_tokens = _tokenize(content)
        if not doc_tokens:
            return 0.0
        doc_counts = Counter(doc_tokens)
        unique_q = set(query_tokens)

        if not idf:
            coverage = sum(1 for tok in unique_q if doc_counts[tok] > 0) / len(unique_q)
            tf_bonus = sum(
                min(1.0, doc_counts[tok] / 2.0) for tok in unique_q if doc_counts[tok] > 0
            ) / len(unique_q)
            return round(min(1.0, (0.75 * coverage) + (0.25 * tf_bonus)), 4)

        # BM25-style IDF-weighted coverage + TF saturation + lightweight typo tolerance
        total_idf = sum(idf.get(t, 1.0) for t in unique_q) or 1.0
        matched_weight = 0.0
        doc_vocab = list(doc_counts.keys())
        for tok in unique_q:
            tf = doc_counts[tok]
            if tf > 0:
                sat = (tf * 2.2) / (tf + 1.2)
                matched_weight += idf.get(tok, 1.0) * min(1.0, sat)
            elif len(tok) >= 4:
                best_ratio = max(
                    (
                        SequenceMatcher(None, tok, cand).ratio()
                        for cand in doc_vocab
                        if abs(len(cand) - len(tok)) <= 2 and cand[:1] == tok[:1]
                    ),
                    default=0.0,
                )
                if best_ratio >= 0.80:
                    matched_weight += idf.get(tok, 1.0) * 0.75 * best_ratio
        return round(min(1.0, matched_weight / total_idf), 4)

    def _semantic_score(
        self, query_vector: List[float], chunk: KnowledgeChunk
    ) -> float:
        chunk_model = chunk.metadata.get("embedding_model")
        chunk_vector = chunk.embedding
        if (
            not chunk_vector
            or len(chunk_vector) != len(query_vector)
            or (chunk_model and chunk_model != self._embedding_provider.model_id)
        ):
            chunk_vector = self._embedding_provider.embed_text(chunk.content)
        return cosine_similarity(query_vector, chunk_vector)

    def search(
        self,
        query: str,
        top_k: int = 3,
        mode: RetrievalMode = "hybrid",
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        published_only: bool = True,
        source_type: Optional[str] = None,
        min_score: float = 0.0,
        candidate_limit: int = 20,
        use_reranker: bool = True,
    ) -> List[RetrievedChunk]:
        """Search stored chunks with filtering, scoring, RRF, and optional reranking."""
        cleaned_query = query.strip()
        if not cleaned_query or top_k < 1:
            return []

        all_chunks = [
            c
            for c in self._repository.list_chunks()
            if self._matches_filters(c, category, tags, published_only, source_type)
        ]
        if not all_chunks:
            return []

        query_tokens = _tokenize(cleaned_query)
        idf = self._compute_idf(all_chunks) if mode in {"keyword", "hybrid", "rrf"} else {}
        query_vector = (
            self._embedding_provider.embed_text(cleaned_query)
            if mode in {"semantic", "hybrid", "rrf"}
            else []
        )

        kw_scores: Dict[str, float] = {}
        sem_scores: Dict[str, float] = {}
        chunk_map: Dict[str, KnowledgeChunk] = {}

        for chunk in all_chunks:
            chunk_map[chunk.chunk_id] = chunk
            if mode in {"keyword", "hybrid", "rrf"}:
                kw_scores[chunk.chunk_id] = self._keyword_score(
                    query_tokens, chunk.content, idf
                )
            if mode in {"semantic", "hybrid", "rrf"}:
                sem_scores[chunk.chunk_id] = self._semantic_score(query_vector, chunk)

        final_scores: Dict[str, float] = {}
        if mode == "rrf":
            k_rrf = 60.0
            kw_ranked = sorted(
                [cid for cid, s in kw_scores.items() if s > 0.0],
                key=lambda cid: (-kw_scores[cid], cid),
            )
            sem_ranked = sorted(
                [cid for cid, s in sem_scores.items() if s > 0.0],
                key=lambda cid: (-sem_scores[cid], cid),
            )
            rrf_raw: Dict[str, float] = {}
            for rank, cid in enumerate(kw_ranked, start=1):
                rrf_raw[cid] = rrf_raw.get(cid, 0.0) + (1.0 / (k_rrf + rank))
            for rank, cid in enumerate(sem_ranked, start=1):
                rrf_raw[cid] = rrf_raw.get(cid, 0.0) + (1.0 / (k_rrf + rank))
            max_possible = 2.0 / (k_rrf + 1.0)
            for cid, val in rrf_raw.items():
                final_scores[cid] = round(min(1.0, val / max_possible), 4)
        else:
            for cid in chunk_map:
                if mode == "keyword":
                    final_scores[cid] = kw_scores[cid]
                elif mode == "semantic":
                    final_scores[cid] = sem_scores[cid]
                else:
                    final_scores[cid] = round(
                        (0.6 * kw_scores[cid]) + (0.4 * sem_scores[cid]), 4
                    )

        results: List[RetrievedChunk] = []
        for cid, score in final_scores.items():
            if score > 0.0 and score >= min_score:
                ch = chunk_map[cid]
                results.append(
                    RetrievedChunk(
                        chunk_id=ch.chunk_id,
                        document_id=ch.document_id,
                        content=ch.content,
                        score=score,
                        retrieval_mode=mode,
                        metadata=dict(ch.metadata),
                    )
                )

        results.sort(key=lambda r: (-r.score, r.chunk_id))
        candidates = results[: max(top_k, candidate_limit)]

        if use_reranker and self._reranker is not None and candidates:
            return self._reranker.rerank(cleaned_query, candidates, top_k=top_k)

        return candidates[:top_k]
