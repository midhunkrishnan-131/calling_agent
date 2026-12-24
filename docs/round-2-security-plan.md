# Diya AI 2.0 — Round 2 Security Plan

## 1. Authentication & Role-Based Access Control (RBAC)

- **Admin Authentication:** Require valid Supabase Auth JWTs (`Authorization: Bearer <token>`) on all `/api/v1/knowledge/*`, `/api/v1/evaluation/*`, `/api/v1/diya/prompts*`, and `/api/v1/diya/chat` / `/sessions/*` endpoints.
- **Roles:**
  - `admin`: Full access (upload/delete/publish documents, FAQ CRUD, prompt updates, run evaluations, convert unanswered questions).
  - `reviewer`: Read-only access to documents, evaluation runs, and unanswered questions; can add human review scores.
  - `viewer`: Read-only overview and health/status.
- **Public Endpoints:** Only `GET /health` (minimal status, no internals) and signed Sarvam webhook endpoints (`/api/v1/integrations/sarvam/webhooks/*` protected by HMAC-SHA256).

## 2. Session & Token Security

- Validate JWT signature, `exp`, `iss`, and `aud` server-side on every request.
- Never store or expose service-role keys, `SARVAM_API_KEY`, or `SARVAM_WEBHOOK_SECRET` in `frontend/` or API responses.
- Keep `SUPABASE_SERVICE_ROLE_KEY` strictly on the FastAPI server; enforce RLS for user-scoped queries.

## 3. Webhook & Upload Hardening

- **Sarvam Webhooks:** Require `SARVAM_WEBHOOK_SECRET` to be non-empty in staging/production (`APP_ENV != "development"`), rejecting unsigned or invalid-HMAC requests with `401`.
- **File Uploads:** Maintain Round 1 extension, magic-byte/ZIP, size-limit, and filename-sanitization guards; add virus/malware scanning hook if required by compliance.
- **CORS:** Restrict `CORS_ORIGINS` strictly to the deployed Reach Us OS / Admin Dashboard HTTPS origins (no localhost origins in production).

## 4. Dependency & Audit Controls

- Run `pip-audit` in CI on every dependency change.
- Log all admin mutations (`actor_id`, `action`, `resource_id`, `timestamp`) to an append-only audit log.
