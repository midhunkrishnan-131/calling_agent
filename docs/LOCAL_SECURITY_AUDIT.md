# Diya AI 2.0 — Local Security Audit

**Disclaimer:** This is an internal engineering security audit for the local release candidate, **not** a formal security certification.

## Findings by Severity

| Severity | Finding | Status / Mitigation |
| --- | --- | --- |
| **Critical** | None | — |
| **High** | None | — |
| **Medium** | `LoginRateLimiter` is process-local in-memory | Acceptable for single-worker local dev; move to SQLite/Redis for multi-worker production. |
| **Medium** | `pip-audit` / `safety` dependency CVE scan not run | `pip check` passed (`No broken requirements found`); add `pip-audit` in CI before production. |
| **Low** | Local SQLite file (`data/diya_local.db`) relies on OS user filesystem ACLs | `.gitignore` excludes `*.db*` and `.env`; keep DB outside web root. |

## Verified Security Controls

- **Password Hashing:** Argon2id (`argon2-cffi`), min 8 chars, no plaintext passwords stored or logged.
- **Session Security:** Cryptographically random tokens (`secrets.token_urlsafe(32)`), SHA-256 hashed in SQLite `admin_sessions`, `HttpOnly` + `SameSite=Lax` cookies, configurable expiration & revocation.
- **CSRF Protection:** Double-submit `diya_csrf` cookie vs `X-CSRF-Token` header on all mutations (`POST`/`PUT`/`PATCH`/`DELETE`).
- **RBAC & Fail-Closed Auth:** All `/api/v1/*` admin endpoints enforce `require_roles(...)`; `401` on missing/expired/revoked session, `403` on insufficient role, logged to SQLite `audit_logs`.
- **SQL Injection & File Upload Safety:** Parameterized `sqlite3` queries throughout; extension + magic-byte/ZIP + size + filename-sanitization guards on uploads.
- **Secrets & Error Handling:** `.gitignore` excludes `.env`; `.env.example` contains placeholders only; unhandled `500` errors return sanitized JSON without stack traces.
