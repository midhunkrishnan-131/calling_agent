# Stage 7I: Database Recovery Report

## 1. Verified Scenarios (`test_7i_sqlite_recovery_lock_rollback_fk_and_temp_unavailable`)
- **Foreign-Key Violations:** Inserting a `knowledge_chunks` row with a nonexistent `document_id` raises `sqlite3.IntegrityError` (`PRAGMA foreign_keys = ON`).
- **Interrupted Write / Rollback:** Raising an exception mid-transaction inside `with db.connection()` rolls back cleanly; no partial row persists.
- **Database Lock:** An exclusive lock from another connection raises `sqlite3.OperationalError` on timeout; once released, `verify_sqlite_integrity()` confirms `integrity_ok=True` and `foreign_keys_ok=True`.
- **Unavailable DB Path & Recovery:** `GET /ready` reports `status="degraded"` when `sqlite_db_path` points to an invalid path, and immediately recovers to `status="ready"` when restored to a valid DB without restarting the app.
