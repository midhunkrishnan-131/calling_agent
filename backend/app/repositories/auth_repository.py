"""SQLite repository for admin accounts, hashed sessions, and audit logs."""

import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.repositories.sqlite_db import SQLiteDatabase


@dataclass
class AdminAccount:
    account_id: str
    username: str
    email: str
    password_hash: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


@dataclass
class AdminSession:
    token_hash: str
    account_id: str
    username: str
    role: str
    expires_at: datetime
    created_at: datetime
    revoked: bool


@dataclass
class AuditLogEntry:
    log_id: str
    actor_username: str
    action: str
    resource: str
    status: str
    details: Dict[str, Any]
    created_at: datetime


class SQLiteAuthRepository:
    """Persists admin accounts, hashed sessions, and audit logs in SQLite."""

    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db

    def create_account(
        self,
        username: str,
        email: str,
        password_hash: str,
        role: str,
    ) -> AdminAccount:
        now = datetime.now(timezone.utc)
        account = AdminAccount(
            account_id=f"acct-{uuid.uuid4().hex[:12]}",
            username=username.strip().lower(),
            email=email.strip().lower(),
            password_hash=password_hash,
            role=role,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO admin_accounts (
                    account_id, username, email, password_hash, role, is_active, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    account.account_id,
                    account.username,
                    account.email,
                    account.password_hash,
                    account.role,
                    1,
                    account.created_at.isoformat(),
                    account.updated_at.isoformat(),
                ),
            )
        return account

    def _row_to_account(self, row: Any) -> AdminAccount:
        return AdminAccount(
            account_id=row["account_id"],
            username=row["username"],
            email=row["email"],
            password_hash=row["password_hash"],
            role=row["role"],
            is_active=bool(row["is_active"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def get_account_by_username(self, username: str) -> Optional[AdminAccount]:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM admin_accounts WHERE username = ?",
                (username.strip().lower(),),
            ).fetchone()
        return self._row_to_account(row) if row else None

    def get_account_by_id(self, account_id: str) -> Optional[AdminAccount]:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM admin_accounts WHERE account_id = ?",
                (account_id,),
            ).fetchone()
        return self._row_to_account(row) if row else None

    def count_accounts(self) -> int:
        with self._db.connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM admin_accounts").fetchone()
        return int(row["cnt"]) if row else 0

    def list_accounts(self) -> List[AdminAccount]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM admin_accounts ORDER BY created_at ASC"
            ).fetchall()
        return [self._row_to_account(r) for r in rows]

    def create_session(
        self,
        token_hash: str,
        account_id: str,
        username: str,
        role: str,
        expires_at: datetime,
    ) -> AdminSession:
        now = datetime.now(timezone.utc)
        session = AdminSession(
            token_hash=token_hash,
            account_id=account_id,
            username=username,
            role=role,
            expires_at=expires_at,
            created_at=now,
            revoked=False,
        )
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO admin_sessions (
                    token_hash, account_id, username, role, expires_at, created_at, revoked
                ) VALUES (?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    session.token_hash,
                    session.account_id,
                    session.username,
                    session.role,
                    session.expires_at.isoformat(),
                    session.created_at.isoformat(),
                ),
            )
        return session

    def get_session(self, token_hash: str) -> Optional[AdminSession]:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM admin_sessions WHERE token_hash = ?",
                (token_hash,),
            ).fetchone()
        if not row:
            return None
        return AdminSession(
            token_hash=row["token_hash"],
            account_id=row["account_id"],
            username=row["username"],
            role=row["role"],
            expires_at=datetime.fromisoformat(row["expires_at"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            revoked=bool(row["revoked"]),
        )

    def revoke_session(self, token_hash: str) -> bool:
        with self._db.connection() as conn:
            cur = conn.execute(
                "UPDATE admin_sessions SET revoked = 1 WHERE token_hash = ? AND revoked = 0",
                (token_hash,),
            )
        return cur.rowcount > 0

    def write_audit_log(
        self,
        actor_username: str,
        action: str,
        resource: str,
        status: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> AuditLogEntry:
        now = datetime.now(timezone.utc)
        entry = AuditLogEntry(
            log_id=f"log-{uuid.uuid4().hex[:12]}",
            actor_username=actor_username,
            action=action,
            resource=resource,
            status=status,
            details=details or {},
            created_at=now,
        )
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (
                    log_id, actor_username, action, resource, status, details_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.log_id,
                    entry.actor_username,
                    entry.action,
                    entry.resource,
                    entry.status,
                    json.dumps(entry.details),
                    entry.created_at.isoformat(),
                ),
            )
        return entry

    def list_audit_logs(self, limit: int = 100) -> List[AuditLogEntry]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            AuditLogEntry(
                log_id=r["log_id"],
                actor_username=r["actor_username"],
                action=r["action"],
                resource=r["resource"],
                status=r["status"],
                details=json.loads(r["details_json"]),
                created_at=datetime.fromisoformat(r["created_at"]),
            )
            for r in rows
        ]
