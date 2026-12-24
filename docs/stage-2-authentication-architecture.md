# Diya AI 2.0 — Stage 2 Authentication Architecture

## Components

- **Password Hashing (`app/auth/security.py`)**: Uses **Argon2id** (`argon2-cffi`) with minimum 8-character password enforcement. Plaintext passwords are never stored or logged.
- **Session Tokens (`app/auth/security.py`, `app/repositories/auth_repository.py`)**: `secrets.token_urlsafe(32)` generates opaque session tokens; only their **SHA-256 hash** (`hash_session_token`) is persisted in SQLite `admin_sessions` with `expires_at` and `revoked` flags.
- **Cookies & CSRF (`app/auth/rbac.py`, `app/api/routes/auth.py`)**:
  - `diya_session`: `HttpOnly`, `SameSite=Lax`, `Secure` configurable via `COOKIE_SECURE`.
  - `diya_csrf`: Double-submit CSRF cookie verified in constant time (`hmac.compare_digest`) against `X-CSRF-Token` on all `POST`, `PUT`, `PATCH`, and `DELETE` requests.
- **Brute-Force Protection (`app/auth/rate_limiter.py`)**: Sliding-window `LoginRateLimiter` keyed by `(username, client_ip)` (`LOGIN_MAX_ATTEMPTS`, `LOGIN_LOCKOUT_SECONDS`), returning `429 RATE_LIMIT_EXCEEDED`.
- **Safe Owner Bootstrap (`app/auth/bootstrap.py`, `app/services/auth_service.py`)**: No hardcoded default passwords exist in source code. Local Owners are created via `python -m app.auth.bootstrap` or explicit `LOCAL_OWNER_BOOTSTRAP_PASSWORD` in `.env` (`APP_ENV=development` only).
- **Audit Logging (`audit_logs` table)**: Records `LOGIN` (success/failure/locked), `LOGOUT`, `ACCOUNT_CREATE`, `CSRF_FAILED`, and `AUTHZ_DENIED`.
