# Diya AI 2.0 — Stage 7A: Neural Embedding Architecture

## Provider Abstraction (`app/knowledge/embeddings.py`)

- **`EmbeddingProvider` (ABC):** Defines `provider_name`, `model_id`, `dimensions`, `embed_text(text)`, and `embed_batch(texts)`.
- **`HashingEmbeddingProvider` (`local-hashing-v2:256`):** Deterministic 256-dim unigram/bigram/trigram feature hashing; always available offline.
- **`NeuralEmbeddingProvider` (`sentence-transformers/all-MiniLM-L6-v2:384`):**
  - Lazy-loaded and cached on first call.
  - Configurable `EMBEDDING_MODEL_NAME`, `EMBEDDING_BATCH_SIZE` (`32`), `EMBEDDING_DEVICE` (`cpu`), and `EMBEDDING_ALLOW_DOWNLOAD` (`False` by default so production startup never auto-downloads models).
  - Normalizes vectors (`normalize_embeddings=True`) and validates output dimensions.
- **`FallbackEmbeddingProvider`:** Uses `NeuralEmbeddingProvider` when available; on `EmbeddingModelUnavailableError`, falls back to `HashingEmbeddingProvider` and sets `using_fallback=True` without claiming neural embeddings are active.

## Storage Compatibility (`app/services/knowledge_service.py`, `retriever.py`)

- Every chunk stores `embedding_model` and `embedding_dimensions` in `chunk.metadata`.
- `KnowledgeRetriever._semantic_score` checks both `len(chunk.embedding)` and `chunk.metadata["embedding_model"]`; if they differ from the active provider, it re-embeds `chunk.content` in memory without overwriting existing SQLite rows.
