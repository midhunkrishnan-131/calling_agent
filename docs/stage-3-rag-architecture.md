# Diya AI 2.0 — Stage 3 RAG Architecture

## Improvements Implemented

1. **Boundary-Aware Chunking (`app/knowledge/chunking.py`)**:
   - `_find_split_end` snaps chunk boundaries to `\n\n`, `. `, `! `, `? `, `\n`, or `" "` when within the second half of `chunk_size`, avoiding mid-word splits while preserving exact `chunk_size` and `chunk_overlap` configuration.
   - Enriched chunk metadata with `char_start`, `char_end`, and `word_count` alongside `document_id`, `title`, `source_name`, `source_type`, `category`, `tags`, `is_published`, and `version`.
2. **Weighted Feature-Hashing Embeddings (`app/knowledge/embeddings.py`)**:
   - Upgraded `HashingEmbeddingProvider` (`local-hashing-v2`, 256 dimensions) to combine word unigrams, word bigrams (`w1_w2`), and character trigrams with sublinear TF weighting (`1 + log(tf)`).
   - `KnowledgeRetriever._semantic_score` automatically re-embeds legacy-dimension chunks if dimensions differ.
3. **Hybrid Scoring & Deterministic Ranking (`app/knowledge/retriever.py`)**:
   - `_keyword_score` combines unique query-token coverage (`0.75`) with sublinear TF density (`0.25`).
   - Hybrid mode blends `0.6 * keyword + 0.4 * semantic`, sorted deterministically by `(-score, chunk_id)`.
