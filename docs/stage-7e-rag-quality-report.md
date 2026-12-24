# Stage 7E: RAG Quality Report

## 1. Improvements Implemented
- **Unicode & Malayalam Tokenization (`backend/app/knowledge/query_processor.py`, `retriever.py`, `grounding.py`):** Expanded token regex from `[a-z0-9]+` to `[a-z0-9\u0d00-\u0d7f]+` so Malayalam script words are tokenized, indexed by BM25, and counted in `assess_grounding()`.
- **Follow-up Resolution (`query_processor.py`):** Prefixes in `_FOLLOW_UP_PREFIXES` (including `"what about"`, `"how about"`, `"tell me more"`, `"what are their"`, `"how much"`) now classify as `follow_up` and preserve non-filler follow-up terms alongside the prior user message.
- **Spelling-Mistake Tolerance (`retriever.py`):** Added deterministic `SequenceMatcher` (>= 0.80 ratio, same first character, length >= 4) fallback in `_keyword_score` with a `0.75` weight discount when exact BM25 token matches miss typos like `"suport"` or `"refnd"`.

## 2. Labelled Benchmark Results (Offline / Mock Provider)
Executed via `test_stage7e_rag_quality_benchmark` and benchmark script:

| Metric | Measured Result | Scope / Notes |
| --- | --- | --- |
| `Recall@3` | `1.00` (5/5) | Measured with `min_score=0.0` across exact, paraphrased, and typo queries |
| `Recall@5` | `1.00` (5/5) | Measured with `min_score=0.0` |
| `MRR` | `0.80` | Deterministic hybrid (`0.6 * BM25 + 0.4 * semantic`) |
| `OOD Rejection Rate` | `1.00` (2/2) | Out-of-domain queries rejected (`grounded=False`) at `retrieval_min_score=0.35` |
| `Retrieval Avg Latency` | `2.02 ms` | Local SQLite + `HashingEmbeddingProvider` |

## 3. Trade-offs & Limitations
- Thresholds (`retrieval_min_score`) were **not** artificially lowered to inflate grounded scores; under `HashingEmbeddingProvider`, paraphrases with many filler words can score below `0.35` until `NeuralEmbeddingProvider` (`all-MiniLM-L6-v2`) is active.
- Contradictory documents return grounded evidence from both sources; resolving factual contradictions requires live LLM reasoning (pending `SARVAM_API_KEY`).
