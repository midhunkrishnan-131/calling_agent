# Diya AI 2.0 — Stage 7B: Grounding & Confidence

Implemented in `app/knowledge/grounding.py` and `app/knowledge/context_builder.py`:

- **`ContextBuilder`:** Removes duplicate chunks, merges consecutive chunks from the same `document_id`, and enforces `MAX_RAG_CONTEXT_CHARS` (`1800` chars) while preserving source metadata.
- **`assess_grounding()`:** Separates raw retrieval similarity from answer evidence coverage (`evidence_coverage` = fraction of non-stopword query terms supported in selected chunks).
- Assigns `confidence_level` (`high`, `medium`, `low`, `insufficient`) and forces a controlled fallback (`grounded=False`) when evidence is insufficient—never fabricating citations or unsupported company claims.
