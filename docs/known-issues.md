# Diya AI 2.0 — Known Issues & Fixed Bugs

## Bugs Discovered & Fixed in Phase 12

1. **False-positive RAG grounding on partial company-name overlap (`retrieval_min_score` too low)**
   - **Symptom:** Scenario B (`"Does Aurelia Tech manufacture bicycles?"`) matched the `"Aurelia Tech"` refund FAQ with `score ~ 0.34 > 0.15`, returning `grounded: true` instead of the missing-knowledge fallback.
   - **Fix:** Raised default `retrieval_min_score` from `0.15` to `0.40` in `backend/app/core/config.py` and `backend/app/ai/engine.py`.
   - **Verification:** Scenario B and all 39 `pytest` tests passed after the fix.

## Known Limitations / Open Items

1. **Interactive Browser UI Verification Blocked:** Chrome DevTools `DevToolsActivePort` was not enabled; interactive UI clicks and responsive mobile rendering need manual browser verification.
2. **Local Hashing Embeddings:** `HashingEmbeddingProvider` is lexical/subword-based and does not capture deep neural semantic synonyms.
3. **In-Memory Conversation Sessions:** `ContextManager` sessions reset on server restart (knowledge base, prompts, and evaluation runs persist in `backend/data/*.json`).
4. **No Admin Authentication Yet:** Intentionally deferred from Stage 1; required before any staging/production exposure.
5. **Unused Root `.venv`:** A `.venv` directory exists at the repo root alongside `backend/.venv`.
6. **Starlette Deprecation Warning:** FastAPI `0.168.3` `TestClient` emits 1 `StarletteDeprecationWarning` (`httpx` vs `httpx2`).
