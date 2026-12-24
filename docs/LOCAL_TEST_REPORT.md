# Diya AI 2.0 — Local Test Report (Stage 5)

**Suite:** `backend/tests/` (`pytest -v`)  
**Total Tests:** `54` | **Passed:** `54` | **Failed:** `0` | **Skipped:** `0`

## Coverage Summary

- **Health & Core API (`test_health.py`, `test_diya_api.py`):** 7 tests — **PASS**
- **Conversation Engine (`test_conversation_engine.py`):** 9 tests — **PASS**
- **Knowledge Base & RAG (`test_knowledge_base.py`):** 7 tests — **PASS**
- **Admin Dashboard API (`test_admin_dashboard_api.py`):** 4 tests — **PASS**
- **AI Evaluation & Quality (`test_evaluation.py`):** 4 tests — **PASS**
- **Sarvam Adapter & Integration (`test_sarvam_adapter.py`, `test_sarvam_integration.py`):** 8 tests — **PASS**
- **SQLite Persistence (`test_sqlite_persistence.py`):** 3 tests — **PASS**
- **Local Auth, RBAC, CSRF & Audit (`test_auth_rbac.py`):** 6 tests — **PASS**
- **Stage 3 Benchmarks & Failure Tests (`test_stage3_benchmarks_and_failures.py`):** 5 tests — **PASS**
- **Playwright Chromium E2E & Responsive (`test_playwright_e2e.py`):** 1 full E2E test — **PASS**
