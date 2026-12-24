# Diya AI 2.0 — Stage 2 Security Test Report

**Status:** **PASS**  
**Test Suite:** `backend/tests/test_auth_rbac.py`

| Test Case | Status | Verified Behaviour |
| --- | --- | --- |
| Argon2id password hashing & verification | **PASS** | Produces `$argon2id$` hash; verifies valid password and rejects wrong password. |
| Unauthenticated access fail-closed | **PASS** | Protected `/api/v1/*` routes return `401 AUTHENTICATION_ERROR`; `/health` remains `200`. |
| Login, hashed token storage, CSRF, logout | **PASS** | Raw token never stored in SQLite; `diya_session` is `HttpOnly`; missing `X-CSRF-Token` returns `403`; logout revokes session. |
| RBAC (`owner`, `admin`, `viewer`) & audit logs | **PASS** | Viewer blocked (`403`) on writes; Admin blocked (`403`) on audit logs/account creation; `AUTHZ_DENIED` recorded in `audit_logs`. |
| Brute-force lockout & session expiration | **PASS** | Exceeding `login_max_attempts` triggers `429 RATE_LIMIT_EXCEEDED`; expired session returns `401`. |
| Session persistence across backend restart | **PASS** | Fresh `AuthService` + `SQLiteDatabase` validates existing session cookie seamlessly. |
