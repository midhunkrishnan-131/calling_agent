# Diya AI 2.0 — Local Known Issues

1. **Local Hashing Embeddings:** `HashingEmbeddingProvider` (`local-hashing-v2`) uses weighted word/subword feature hashing; it does not capture deep neural semantic synonyms (e.g., *"cost"* vs *"pricing"*).
2. **In-Process Rate Limiter:** `LoginRateLimiter` is stored in worker memory; multi-worker production deployments will need a shared store (Redis or SQLite/PostgreSQL).
3. **Mock Voice & AI Providers:** `MockAIProvider` and `MockSarvamProvider` are active in local mode; live LLM/voice synthesis is deferred to Supabase + Sarvam staging integration.
4. **Unused Root `.venv`:** A `.venv` folder exists at the repository root alongside `backend/.venv` (excluded via `.gitignore`).
5. **Starlette Deprecation Warning:** FastAPI `0.168.3` `TestClient` emits 1 `StarletteDeprecationWarning` (`httpx` vs `httpx2`).
6. **Dependency CVE Scan:** `pip-audit` is not installed locally (`pip check` passed with 0 broken requirements).
