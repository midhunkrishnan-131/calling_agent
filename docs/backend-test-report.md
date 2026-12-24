# Diya AI 2.0 — Backend Test Report

**Status:** **PASS**  
**Command:** `.\.venv\Scripts\python.exe -m pytest -v` (executed in `backend/` after final edit)  
**Result:** **39 passed, 0 failed, 0 skipped, 1 warning in 0.83s**

## Suite Breakdown

| Test File | Tests | Status | Scope |
| --- | --- | --- | --- |
| `tests/test_health.py` | 1 | **PASS** | `GET /health` |
| `tests/test_diya_api.py` | 6 | **PASS** | Status, `/test-message`, empty/blank/invalid JSON, 500 error sanitization |
| `tests/test_conversation_engine.py` | 9 | **PASS** | Prompts, multi-turn, window, reset, provider/response errors, Sarvam stub |
| `tests/test_knowledge_base.py` | 7 | **PASS** | PDF/DOCX extraction, security, chunking, duplicates, FAQs, search, restart persistence, RAG fallback |
| `tests/test_admin_dashboard_api.py` | 4 | **PASS** | Publish toggle, FAQ CRUD, prompt get/preview/save, static dashboard serving |
| `tests/test_evaluation.py` | 4 | **PASS** | Datasets, evaluation runs, regression comparison, unanswered-to-FAQ conversion |
| `tests/test_sarvam_adapter.py` | 4 | **PASS** | Auth masking, `MockSarvamProvider` scenarios, adapter integration, webhook signature |
| `tests/test_sarvam_integration.py` | 4 | **PASS** | `SarvamHttpClient` retries/timeouts/malformed JSON, webhooks, duplicates |
