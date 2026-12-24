# Diya AI 2.0 — Evaluation Metrics

## Automated Heuristic Metrics vs Human Review

All automated scores in `CaseMetricScores` are **deterministic heuristics** (suffix `_heuristic`) and are explicitly separated from `human_reviewed` / `human_score` / `human_notes`. Automated heuristics do **not** replace human judgment.

## Implemented Metrics

1. **`answer_correctness_heuristic`**: Fraction of `expected_keywords` present in the generated response (`0.0–1.0`).
2. **`retrieval_relevance_heuristic`**: Combines top retrieved chunk similarity score (`0.5 * top_score`) with expected `relevant_source` title match (`+0.5`) when grounding is expected.
3. **`source_grounding_heuristic`**: `1.0` if `grounded == expect_grounded`, else `0.0`.
4. **`context_retention_heuristic`**: Verifies multi-turn follow-up execution within the same session.
5. **`fallback_correctness_heuristic`**: Confirms missing-knowledge and out-of-scope queries trigger controlled fallbacks without inventing company facts.
6. **`response_latency_ms`**: Real wall-clock execution time measured via `time.perf_counter()`.
7. **`error_rate`**: Fraction of test cases that raised an unexpected execution error.
