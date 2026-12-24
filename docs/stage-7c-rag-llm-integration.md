# Diya AI 2.0 — Stage 7C: RAG & LLM Integration

- `ConversationEngine` runs Stage 7B query preprocessing, hybrid retrieval, `ContextBuilder`, and `assess_grounding()` before calling the LLM provider.
- Retrieved evidence is sanitized (`sanitize_retrieved_evidence`) and wrapped in `<retrieved_evidence>` delimiters, instructing the LLM to keep answers concise for voice, distinguish retrieved facts from general knowledge, and state unavailability when evidence is insufficient.
