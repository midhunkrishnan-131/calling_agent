"""Local authentication, session management, RBAC, and audit logging service."""

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import List, Tuple

from app.auth.rate_limiter import LoginRateLimiter
from app.auth.security import (
    AuthenticationError,
    RateLimitError,
    generate_csrf_token,
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)
from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.repositories.auth_repository import (
    AdminAccount,
    AdminSession,
    AuditLogEntry,
    SQLiteAuthRepository,
)
from app.repositories import factory

logger = get_logger("diya.auth")


class DuplicateAccountError(Exception):
    """Raised when creating an account with an existing username or email."""


class AuthService:
    """Handles local admin authentication, sessions, and audit logging."""

    def __init__(
        self,
        settings: Settings | None = None,
        repository: SQLiteAuthRepository | None = None,
        rate_limiter: LoginRateLimiter | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        if repository is None:
            self.repository = factory.auth_repository(self.settings)
        else:
            self.repository = repository
        self.rate_limiter = rate_limiter or LoginRateLimiter(
            max_attempts=self.settings.login_max_attempts,
            lockout_seconds=self.settings.login_lockout_seconds,
        )
        self._maybe_bootstrap_owner_from_env()

    def _maybe_bootstrap_owner_from_env(self) -> None:
        """Optionally create initial local Owner if explicitly configured in env.

        Never creates an account with a hardcoded or predictable password.
        """
        if self.settings.app_env != "development":
            return
        if self.repository.count_accounts() > 0:
            return
        pw = self.settings.local_owner_bootstrap_password.strip()
        if not pw:
            return
        username = (self.settings.local_owner_bootstrap_username or "owner").strip().lower()
        email = (self.settings.local_owner_bootstrap_email or "owner@local.dev").strip().lower()
        self.create_account(
            username=username,
            email=email,
            password=pw,
            role="owner",
            actor_username="system_bootstrap",
        )

    def create_account(
        self,
        username: str,
        email: str,
        password: str,
        role: str,
        actor_username: str = "owner",
    ) -> AdminAccount:
        """Create a new local account with Argon2id hashed password."""
        if self.repository.get_account_by_username(username) is not None:
            raise DuplicateAccountError(f"Username '{username}' already exists.")
        pw_hash = hash_password(password)
        try:
            acct = self.repository.create_account(
                username=username,
                email=email,
                password_hash=pw_hash,
                role=role,
            )
        except Exception as exc:
            if "UNIQUE" in str(exc).upper():
                raise DuplicateAccountError("Username or email already exists.") from exc
            raise
        self.repository.write_audit_log(
            actor_username=actor_username,
            action="ACCOUNT_CREATE",
            resource=acct.username,
            status="success",
            details={"role": role},
        )
        return acct

    def login(
        self,
        username: str,
        password: str,
        client_ip: str = "unknown",
    ) -> Tuple[str, str, AdminSession, AdminAccount]:
        """Authenticate credentials and issue a hashed session + CSRF token."""
        cleaned_user = username.strip().lower()
        if self.rate_limiter.is_locked(cleaned_user, client_ip):
            self.repository.write_audit_log(
                actor_username=cleaned_user,
                action="LOGIN",
                resource="/api/v1/auth/login",
                status="locked",
                details={"client_ip": client_ip},
            )
            raise RateLimitError(
                "Too many failed login attempts. Please try again later."
            )

        account = self.repository.get_account_by_username(cleaned_user)
        if (
            account is None
            or not account.is_active
            or not verify_password(password, account.password_hash)
        ):
            self.rate_limiter.record_failure(cleaned_user, client_ip)
            self.repository.write_audit_log(
                actor_username=cleaned_user or "anonymous",
                action="LOGIN",
                resource="/api/v1/auth/login",
                status="failure",
                details={"client_ip": client_ip},
            )
            logger.warning("Failed login attempt", extra={"error_code": "AUTH_FAILED"})
            raise AuthenticationError("Invalid username or password.")

        self.rate_limiter.reset(cleaned_user, client_ip)
        raw_token = generate_session_token()
        token_hash = hash_session_token(raw_token)
        csrf_token = generate_csrf_token()
        expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=self.settings.session_ttl_seconds
        )
        session = self.repository.create_session(
            token_hash=token_hash,
            account_id=account.account_id,
            username=account.username,
            role=account.role,
            expires_at=expires_at,
        )
        self.repository.write_audit_log(
            actor_username=account.username,
            action="LOGIN",
            resource="/api/v1/auth/login",
            status="success",
            details={"role": account.role, "client_ip": client_ip},
        )
        return raw_token, csrf_token, session, account

    def authenticate_session(self, raw_token: str | None) -> AdminAccount:
        """Validate a raw session token against hashed SQLite sessions."""
        if not raw_token or not raw_token.strip():
            raise AuthenticationError("Authentication required.")

        token_hash = hash_session_token(raw_token.strip())
        session = self.repository.get_session(token_hash)
        if session is None or session.revoked:
            raise AuthenticationError("Invalid or revoked session.")

        if session.expires_at <= datetime.now(timezone.utc):
            self.repository.revoke_session(token_hash)
            raise AuthenticationError("Session has expired.")

        account = self.repository.get_account_by_id(session.account_id)
        if account is None or not account.is_active:
            raise AuthenticationError("Account is inactive or unavailable.")
        return account

    def logout(self, raw_token: str | None) -> None:
        """Revoke the active session token in SQLite."""
        if not raw_token or not raw_token.strip():
            return
        token_hash = hash_session_token(raw_token.strip())
        session = self.repository.get_session(token_hash)
        self.repository.revoke_session(token_hash)
        actor = session.username if session else "unknown"
        self.repository.write_audit_log(
            actor_username=actor,
            action="LOGOUT",
            resource="/api/v1/auth/logout",
            status="success",
        )

    def log_authorization_denied(
        self, actor_username: str, resource: str, required_roles: Tuple[str, ...]
    ) -> None:
        self.repository.write_audit_log(
            actor_username=actor_username,
            action="AUTHZ_DENIED",
            resource=resource,
            status="denied",
            details={"required_roles": list(required_roles)},
        )

    def list_accounts(self) -> List[AdminAccount]:
        return self.repository.list_accounts()

    def list_audit_logs(self, limit: int = 100) -> List[AuditLogEntry]:
        return self.repository.list_audit_logs(limit=limit)


@lru_cache
def get_auth_service() -> AuthService:
    """Return shared AuthService instance."""
    return AuthService()
