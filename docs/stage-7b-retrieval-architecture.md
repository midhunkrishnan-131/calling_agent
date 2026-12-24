# Diya AI 2.0 — Stage 7B: Advanced Retrieval Architecture

## Pipeline Flow

```text
User Query (+ recent session turns)
   ↓
RuleBasedQueryProcessor (cleaning, intent, follow-up resolution, rule expansion)
   ↓
KnowledgeRetriever (BM25-IDF keyword + Neural/Hashing semantic + Hybrid / RRF)
   ↓
Optional SafeFallbackReranker (CrossEncoder when cached & enabled)
   ↓
ContextBuilder (deduplication, adjacent chunk merging, max_context_chars budget)
   ↓
assess_grounding (relevance score + query-term evidence coverage)
   ↓
ConversationEngine -> AIProvider (grounded facts or controlled fallback)
```

- Preserves all Stage 7A providers (`HashingEmbeddingProvider`, `NeuralEmbeddingProvider`, `FallbackEmbeddingProvider`) and SQLite persistence.
