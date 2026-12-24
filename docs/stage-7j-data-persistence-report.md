# Stage 7J: Data Persistence & Backup Report

## 1. Container Volume & Permissions
- **Persistent Volume:** `diya_sqlite_data` -> `/app/backend/data` (owned by non-root `diya:diya` `10001:10001`).
- **Database File:** `/app/backend/data/diya_local.db`
- **Backup Location:** `/app/backend/data/backups/<stem>_backup_<UTC>.db` (via `app/repositories/backup.py`).
- **Retention & Restore:** Keep timestamped backups outside container writable layer; restore to a temporary DB path first using `restore_sqlite_backup()` and verify `PRAGMA integrity_check` (`ok`) + `PRAGMA foreign_key_check` (`[]`).
- **Container Restart Behaviour:** Named volume `diya_sqlite_data` preserves SQLite data across `docker compose restart` (live container restart test pending Docker daemon startup; SQLite restart persistence verified in `test_stage7i_reliability.py`).
