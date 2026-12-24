# Diya AI 2.0 — Stage 7B: Known Issues

1. **Cross-Encoder Model Not Pre-Cached:** `cross-encoder/ms-marco-MiniLM-L-6-v2` is not cached locally by default (`RERANKER_ENABLED=False`, `RERANKER_ALLOW_DOWNLOAD=False`); `SafeFallbackReranker` falls back cleanly to RRF/hybrid order until pre-cached.
2. **Rule-Based Query Rewriting Only:** `RuleBasedQueryProcessor` uses deterministic rules and follow-up history; no live LLM query rewriting is integrated.
3. **Conflicting Documents:** When two published documents contradict each other, both matching chunks are surfaced with source attribution so administrators can unpublish/resolve outdated versions.
