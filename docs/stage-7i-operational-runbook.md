# Stage 7I: Operational Runbook (Windows PowerShell)

All commands run from `C:\Users\<user>\OneDrive\Desktop\diya2.0\backend`:

1. **Start Diya locally:**
   `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8012`
2. **Stop Diya safely:** Press `Ctrl+C` in the Uvicorn terminal.
3. **Inspect application logs:** Watch stdout JSON logs (`request_id`, `trace_id`, `error_code`, `duration_ms`).
4. **Identify backend failures:** Check `GET http://127.0.0.1:8012/ready` and the **Monitoring** tab (`#page-monitoring`) for `recent_errors` and `alerts`.
5. **Inspect SQLite health:**
   `.\.venv\Scripts\python.exe -c "from pathlib import Path; from app.repositories.backup import verify_sqlite_integrity; print(verify_sqlite_integrity(Path('data/diya_local.db')))"`
6. **Create a backup:**
   `.\.venv\Scripts\python.exe -c "from app.repositories.backup import create_timestamped_backup; print(create_timestamped_backup('data/diya_local.db', 'data/backups'))"`
7. **Restore a backup (to test path first):**
   `.\.venv\Scripts\python.exe -c "from app.repositories.backup import restore_sqlite_backup; print(restore_sqlite_backup('data/backups/<file>.db', 'data/diya_restored.db'))"`
8. **Recover after provider failure:** Check `GET /ready` (`provider_status`), verify `SARVAM_API_KEY` or `AI_PROVIDER=mock`, and retry (no restart needed for transient 429/timeout).
9. **Investigate high memory usage:** Check `process_memory_mb` and `available_system_memory_mb` in Monitoring (`#page-monitoring`) or `GET /api/v1/monitoring/metrics`.
10. **Diagnose slow AI responses:** Compare `API Latency` vs `AI & RAG Latency` in Monitoring to isolate RAG vs LLM provider latency.
11. **Identify database-lock problem:** Look for `sqlite3.OperationalError: database is locked` in logs; ensure no external SQLite browser holds an exclusive write lock.
12. **Verify application recovery:** Confirm `GET /health` returns `200`, `GET /ready` returns `status: "ready"`, and `alerts` is empty.
