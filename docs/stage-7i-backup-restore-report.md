# Stage 7I: Backup & Restore Report

## 1. Implementation (`backend/app/repositories/backup.py`)
- `create_timestamped_backup(source_db_path, backup_dir)`: Uses `sqlite3.Connection.backup()`, writes `<stem>_backup_<UTC>.db`, and verifies `PRAGMA integrity_check` (`ok`) and `PRAGMA foreign_key_check` (`[]`).
- `restore_sqlite_backup(backup_path, target_db_path)`: Verifies the backup before and after restoring to `target_db_path`.
- Tested in `test_7i_backup_and_restore_into_separate_location`: confirmed ingested document survival in the restored DB and `BackupError` on missing source DB.

## 2. Recovery Commands (Windows PowerShell, from `backend/`)
```powershell
# Create verified timestamped backup
.\.venv\Scripts\python.exe -c "from app.repositories.backup import create_timestamped_backup; print(create_timestamped_backup('data/diya_local.db', 'data/backups'))"

# Restore into a separate test path first
.\.venv\Scripts\python.exe -c "from app.repositories.backup import restore_sqlite_backup; print(restore_sqlite_backup('data/backups/<file>.db', 'data/diya_restored_test.db'))"
```
