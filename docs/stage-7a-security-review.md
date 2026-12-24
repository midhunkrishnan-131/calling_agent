# Diya AI 2.0 — Stage 7A: Security Review

- **No Automatic Model Downloads on Startup:** `EMBEDDING_ALLOW_DOWNLOAD` defaults to `False` (`local_files_only=True`), preventing unexpected outbound Hugging Face network fetches during production startup.
- **No Silent Vector Mixing:** `KnowledgeRetriever._semantic_score` checks `embedding_model` and `dimensions` before computing cosine similarity.
- **Zero Production Changes:** No Supabase, Sarvam, or Vobiz configurations were modified, and `v0.5.0-local-rc1` on `main` remains untouched.
