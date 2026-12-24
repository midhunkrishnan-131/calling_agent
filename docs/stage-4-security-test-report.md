# Diya AI 2.0 — Stage 4 Security Test Report

**Status:** **PASS**

- **Direct API Access Without Auth:** `401 AUTHENTICATION_ERROR` on protected `/api/v1/*` routes.
- **Role Escalation Attempts (Browser `fetch`):**
  - `admin` calling `GET /api/v1/auth/audit-logs` → `403 AUTHORIZATION_ERROR`.
  - `viewer` calling `POST /api/v1/knowledge/faqs` (with CSRF header) → `403 AUTHORIZATION_ERROR`.
- **CSRF Protection:** Missing/invalid `X-CSRF-Token` on mutations → `403 AUTHORIZATION_ERROR`.
- **Session Expiry & Revocation:** Expired or logged-out sessions rejected with `401`.
- **Audit Logging:** `LOGIN`, `ACCOUNT_CREATE`, and `AUTHZ_DENIED` persisted in SQLite `audit_logs`.
