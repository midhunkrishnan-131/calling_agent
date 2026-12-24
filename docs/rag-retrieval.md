# Diya AI 2.0 — RAG Retrieval & Grounding

## Retrieval Modes

`KnowledgeRetriever` supports three explicit modes:

1. **`keyword`**: Tokenizes query (excluding common stop words) and computes normalized term-overlap against chunk text.
2. **`semantic`**: Computes cosine similarity between `HashingEmbeddingProvider` vectors (word + character trigram feature hashing, L2-normalized).
3. **`hybrid`** (default): Weighted blend (`0.6 * keyword + 0.4 * semantic`).

## Metadata Filtering

Queries can filter by:
- `category`
- `tags`
- `source_type` (`pdf`, `docx`, `txt`, `faq`)
- `published_only` (defaults to `True`)

## Grounding & Fallback in Chat

When `POST /api/v1/diya/chat` runs:
1. `ConversationEngine` queries `KnowledgeRetriever` (`hybrid`, `published_only=True`).
2. Matching chunks are passed to the `AIProvider` inside a `[RETRIEVED KNOWLEDGE FACTS]` block, and `ChatResponse.sources` lists the exact `document_id`, `chunk_id`, `title`, `score`, and `excerpt`.
3. If no chunk meets `RETRIEVAL_MIN_SCORE`, `ConversationEngine` signals `[NO RELEVANT KNOWLEDGE FOUND]` and returns a controlled fallback instead of inventing company information.
