# Diya AI 2.0 — Stage 7B: Reranking Evaluation

Implemented in `app/knowledge/reranker.py`:

- **`CrossEncoderReranker`:** Supports `cross-encoder/ms-marco-MiniLM-L-6-v2` with lazy loading, sigmoid score normalization, and `local_files_only=True` when `RERANKER_ALLOW_DOWNLOAD=false`.
- **`SafeFallbackReranker`:** Caches unavailability on `RerankerUnavailableError` and falls back to retrieval order without crashing.
- **Benchmark Observation:** Because `cross-encoder/ms-marco-MiniLM-L-6-v2` was not pre-cached locally in offline mode, `SafeFallbackReranker` activated cleanly (`RERANKER_USED_FALLBACK=True`), preserving `Recall@3=1.000`, `MRR=0.994` (`avg_ms=33.57 ms` vs `26.46 ms` without rerank wrapper).
