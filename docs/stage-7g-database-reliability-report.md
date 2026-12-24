# Stage 7G: Database Reliability Report

## 1. Persistence & Integrity Checks
- **SQLite Integrity (`backend/data/diya_local.db`):**
  - `PRAGMA integrity_check;` -> **`ok`**
  - `PRAGMA foreign_key_check;` -> **`[]`** (0 violations)
- **Restart Persistence (`test_7g_workstream_d_e_f_persistence_eval_and_metrics`):**
  - Re-opening `SQLiteDatabase` confirmed survival of: `admin_accounts`, `knowledge_documents`, `knowledge_chunks`, `faqs`, `prompt_versions`, `conversation_messages`, `evaluation_runs`, `voice_simulations`, `voice_events`, and `audit_logs`.
- **Foreign Keys & Rollback:**
  - Verified `PRAGMA foreign_keys;` returns `1`.
  - Verified raising an exception inside `with db.connection()` rolls back the transaction cleanly (test row not persisted).
  - Verified deleting a document cascades to `knowledge_chunks` and removes it from retrieval results.
