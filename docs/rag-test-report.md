# Diya AI 2.0 — RAG & Knowledge Base Test Report

**Status:** **PASS**

## Verified Workflows (via `pytest` + Live Uvicorn `full_qa_audit.py`)

- **Formats:** PDF (`pypdf`), DOCX (`python-docx`), TXT (UTF-8), and manual FAQs — **PASS**.
- **Edge Cases:** Invalid extensions, spoofed PDF headers, oversized files, empty files, large TXT (>24 KB, >10 chunks), duplicate documents (`409`) — **PASS**.
- **Lifecycle & Stale Chunk Checks:**
  - Unpublishing a document excludes it from `published_only=True` search — **PASS**.
  - Deleting a document removes all associated chunks from `list_chunks()` and search — **PASS**.
  - Local JSON persistence survives service restart — **PASS**.
- **Scenario A & B (Grounding & Fallback):**
  - Published FAQ retrieval returns `grounded: true` with exact source attribution — **PASS**.
  - Unrelated question (`"Does Aurelia Tech manufacture bicycles?"`) returns `grounded: false` and controlled fallback after tuning `retrieval_min_score` from `0.15` to `0.40` — **PASS**.
