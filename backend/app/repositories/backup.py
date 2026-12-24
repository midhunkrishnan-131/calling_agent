"""Safe local SQLite backup, integrity verification, and restore utility (Stage 7I)."""

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


class BackupError(RuntimeError):
    """Raised when SQLite backup, verification, or restore fails."""


@dataclass(frozen=True)
class BackupResult:
    """Metadata for a completed and verified SQLite backup."""

    backup_path: Path
    created_at: str
    size_bytes: int
    integrity_ok: bool
    foreign_keys_ok: bool


def verify_sqlite_integrity(db_path: Path) -> tuple[bool, bool]:
    """Verify SQLite PRAGMA integrity_check and PRAGMA foreign_key_check."""
    if not db_path.exists():
        raise BackupError(f"Database file not found: {db_path.name}")
    with sqlite3.connect(str(db_path), timeout=5.0) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
        fk_issues = conn.execute("PRAGMA foreign_key_check;").fetchall()
    return integrity == "ok", len(fk_issues) == 0


def create_timestamped_backup(source_db_path: str | Path, backup_dir: str | Path) -> BackupResult:
    """Create a timestamped SQLite backup using sqlite3.Connection.backup() and verify it."""
    src = Path(source_db_path)
    if not src.exists():
        raise BackupError(f"Source database does not exist: {src.name}")

    dest_dir = Path(backup_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc)
    stamp = ts.strftime("%Y%m%dT%H%M%SZ")
    dest = dest_dir / f"{src.stem}_backup_{stamp}.db"

    with sqlite3.connect(str(src), timeout=5.0) as src_conn:
        with sqlite3.connect(str(dest), timeout=5.0) as dst_conn:
            src_conn.backup(dst_conn)

    integrity_ok, fk_ok = verify_sqlite_integrity(dest)
    if not integrity_ok or not fk_ok:
        raise BackupError("Backup verification failed integrity or foreign-key check.")

    return BackupResult(
        backup_path=dest,
        created_at=ts.isoformat(),
        size_bytes=dest.stat().st_size,
        integrity_ok=integrity_ok,
        foreign_keys_ok=fk_ok,
    )


def restore_sqlite_backup(backup_path: str | Path, target_db_path: str | Path) -> BackupResult:
    """Verify a backup and restore it safely into target_db_path using SQLite backup API."""
    src = Path(backup_path)
    integrity_ok, fk_ok = verify_sqlite_integrity(src)
    if not integrity_ok or not fk_ok:
        raise BackupError("Backup file failed pre-restore integrity or foreign-key check.")

    target = Path(target_db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(src), timeout=5.0) as src_conn:
        with sqlite3.connect(str(target), timeout=5.0) as dst_conn:
            src_conn.backup(dst_conn)

    t_int, t_fk = verify_sqlite_integrity(target)
    if not t_int or not t_fk:
        raise BackupError("Restored database failed post-restore integrity check.")

    return BackupResult(
        backup_path=target,
        created_at=datetime.now(timezone.utc).isoformat(),
        size_bytes=target.stat().st_size,
        integrity_ok=t_int,
        foreign_keys_ok=t_fk,
    )
