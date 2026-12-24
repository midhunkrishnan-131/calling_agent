"""Copy the local SQLite database into the Supabase "diya2" schema, and back.

    python -m app.repositories.migrate_sqlite_to_supabase              # dry run, no network
    python -m app.repositories.migrate_sqlite_to_supabase --execute    # copy and verify
    python -m app.repositories.migrate_sqlite_to_supabase --export-to data/from_supabase.db

The source database is only read. Every run first takes a verified backup and
copies from that snapshot. Re-running is safe: rows already present and equal
are skipped. Rows that exist with different content stop the run before any
write unless --overwrite is given. Login sessions are not copied.
"""

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional

from app.core.config import get_settings
from app.repositories import factory
from app.repositories.backup import create_timestamped_backup
from app.repositories.sqlite_db import SQLiteDatabase
from app.repositories.supabase_client import SupabaseClient


class Table(NamedTuple):
    name: str
    key: str
    times: tuple = ()
    flags: tuple = ()


# Dependency order: parents before children.
TABLES = (
    Table("admin_accounts", "account_id", ("created_at", "updated_at"), ("is_active",)),
    Table("knowledge_documents", "document_id", ("created_at", "updated_at"), ("is_published",)),
    Table("knowledge_chunks", "chunk_id"),
    Table("faqs", "faq_id", ("created_at", "updated_at"), ("is_published",)),
    Table("prompt_versions", "version_id", ("created_at",), ("is_active",)),
    Table("conversation_messages", "message_id", ("timestamp",)),
    Table("evaluation_datasets", "dataset_id", ("created_at",)),
    Table("evaluation_runs", "run_id", ("created_at",)),
    Table("unanswered_questions", "question_id", ("timestamp",)),
    Table("voice_simulations", "session_id", ("started_at", "ended_at", "created_at", "updated_at")),
    Table("voice_events", "event_id", ("timestamp",)),
    Table("audit_logs", "log_id", ("created_at",)),
    Table("app_settings", "setting_key", ("updated_at",)),
    Table("call_records", "call_id", ("started_at", "ended_at", "created_at", "updated_at")),
)
BATCH_SIZE = 200


class MigrationError(RuntimeError):
    pass


def _normalise(table: Table, row: Dict[str, Any]) -> Dict[str, Any]:
    """Make a SQLite row and a PostgREST row directly comparable."""
    out: Dict[str, Any] = {}
    for column, value in row.items():
        if column == "seq":
            continue
        if column in table.times and value is not None:
            parsed = datetime.fromisoformat(value)
            value = (parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
        elif column in table.flags:
            value = bool(value)
        elif column.endswith("_json") and isinstance(value, str):
            value = json.loads(value)
        out[column] = value
    return out


def _to_postgres(table: Table, row: Dict[str, Any]) -> Dict[str, Any]:
    out = _normalise(table, row)
    for column in table.times:
        if out.get(column) is not None:
            out[column] = out[column].isoformat()
    return out


def read_sqlite(db_path: Path) -> Dict[str, List[Dict[str, Any]]]:
    with closing(sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        existing = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        return {
            t.name: [dict(r) for r in conn.execute(f"SELECT * FROM {t.name} ORDER BY rowid")]
            if t.name in existing
            else []
            for t in TABLES
        }


def compare(client: SupabaseClient, table: Table, source: List[Dict[str, Any]]) -> Dict[str, Any]:
    target = {r[table.key]: _normalise(table, r) for r in client.select(table.name, order=table.key)}
    missing, different = [], []
    for row in source:
        found = target.get(row[table.key])
        if found is None:
            missing.append(row[table.key])
        elif found != _normalise(table, row):
            different.append(row[table.key])
    return {"source": len(source), "target": len(target), "missing": missing, "different": different}


def migrate(
    client: SupabaseClient, snapshot: Dict[str, List[Dict[str, Any]]], overwrite: bool = False
) -> Dict[str, Dict[str, Any]]:
    """Copy a snapshot and return the verification report per table."""
    if not overwrite:
        conflicts = {
            t.name: len(result["different"])
            for t in TABLES
            if (result := compare(client, t, snapshot[t.name]))["different"]
        }
        if conflicts:
            raise MigrationError(
                "Nothing was written. Supabase already holds different rows with the same ids: "
                f"{conflicts}. Check the target, then use --overwrite if SQLite should win."
            )

    resolution = "merge-duplicates" if overwrite else "ignore-duplicates"
    for table in TABLES:
        rows = [_to_postgres(table, r) for r in snapshot[table.name]]
        # Inactive prompts first, so only one row is ever active.
        if table.name == "prompt_versions":
            if overwrite and any(r["is_active"] for r in rows):
                client.update(table.name, {"is_active": True}, {"is_active": False})
            rows.sort(key=lambda r: r["is_active"])
        for start in range(0, len(rows), BATCH_SIZE):
            client.insert(
                table.name, rows[start : start + BATCH_SIZE], on_conflict=table.key, resolution=resolution
            )
    client.rpc("reset_identity_sequences")

    return {t.name: compare(client, t, snapshot[t.name]) for t in TABLES}


def verified(report: Dict[str, Dict[str, Any]]) -> bool:
    return not any(r["missing"] or r["different"] for r in report.values())


def export_to_sqlite(client: SupabaseClient, destination: Path) -> Dict[str, int]:
    """Write Supabase data into a new SQLite file (for rollback after cutover)."""
    if destination.exists():
        raise MigrationError(f"{destination} already exists. Choose a new file name.")
    database = SQLiteDatabase(destination)
    counts: Dict[str, int] = {}
    with database.connection() as conn:
        for table in TABLES:
            order = {"voice_events": "seq"}.get(table.name, table.key)
            rows = client.select(table.name, order=order)
            for row in rows:
                row.pop("seq", None)
                values = [
                    json.dumps(v, ensure_ascii=False) if c.endswith("_json") else int(v) if isinstance(v, bool) else v
                    for c, v in row.items()
                ]
                conn.execute(
                    f"INSERT INTO {table.name} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
                    values,
                )
            counts[table.name] = len(rows)
    return counts


def main(argv: Optional[List[str]] = None) -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--execute", action="store_true", help="write to Supabase (default is a dry run)")
    mode.add_argument("--export-to", type=Path, help="copy Supabase into a new SQLite file")
    parser.add_argument("--overwrite", action="store_true", help="let SQLite replace differing rows")
    parser.add_argument("--sqlite", type=Path, default=Path(settings.sqlite_db_path))
    parser.add_argument("--backup-dir", type=Path, help="default: <database folder>/backups")
    args = parser.parse_args(argv)

    try:
        if args.execute or args.export_to:
            if settings.app_env == "production":
                raise MigrationError("This tool does not run with APP_ENV=production.")
            if settings.storage_backend != "supabase":
                raise MigrationError("Set STORAGE_BACKEND=supabase and APP_ENV=isolated_dev or staging.")
        if args.export_to:
            counts = export_to_sqlite(factory.get_supabase_client(settings), args.export_to)
            print(json.dumps({"exported_to": str(args.export_to), "rows": counts}, indent=2))
            return 0

        backup = create_timestamped_backup(args.sqlite, args.backup_dir or args.sqlite.parent / "backups")
        print(f"Verified backup: {backup.backup_path}")
        snapshot = read_sqlite(backup.backup_path)
        if not args.execute:
            for name, rows in snapshot.items():
                print(f"  {name:24} {len(rows):>7}")
            print("Dry run: nothing was sent. Add --execute to copy.")
            return 0

        client = factory.get_supabase_client(settings)
        print(f"Target: {settings.supabase_url}")
        report = migrate(client, snapshot, overwrite=args.overwrite)
    except Exception as exc:  # report the reason without a traceback full of row data
        print(f"Migration failed: {exc}", file=sys.stderr)
        return 1

    print(f"  {'table':24} {'source':>7} {'target':>7} {'missing':>8} {'differs':>8}")
    for name, r in report.items():
        print(f"  {name:24} {r['source']:>7} {r['target']:>7} {len(r['missing']):>8} {len(r['different']):>8}")
    print("VERIFIED" if verified(report) else "VERIFICATION FAILED")
    return 0 if verified(report) else 1


if __name__ == "__main__":
    sys.exit(main())
