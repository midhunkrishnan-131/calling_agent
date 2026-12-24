# Diya AI 2.0 — Stage 6B: Authentication & Security Architecture

## 1. Proposed Authentication Boundary

```mermaid
sequenceDiagram
    participant U as "Admin / Reach Us OS UI"
    participant S as "Supabase Auth"
    participant F as "Diya FastAPI Backend"
    participant DB as "Supabase PostgreSQL (RLS)"

    U->>S: Sign in (Email / Password / SSO)
    S-->>U: Supabase Access JWT
    U->>F: API Request + Bearer JWT (+ CSRF if cookie-based)
    F->>F: Verify JWT signature, exp, iss, aud
    F->>DB: Resolve Owner / Admin / Viewer role
    F-->>U: Authorized response or 401/403 + Audit Log
```

## 2. Security Decisions & Status Labels

| Control | Design | Label |
| --- | --- | --- |
| Local Argon2id + SQLite `HttpOnly` sessions + CSRF (`v0.5.0-local-rc1`) | Verified in Stage 2 & Stage 4 Playwright E2E | **Verified** |
| Supabase JWT verification in FastAPI (`get_current_user`) | Verify JWT via Supabase JWKS / `SUPABASE_JWT_SECRET` server-side | **Proposed** |
| Role mapping (`owner`, `admin`, `viewer`) | Map existing Reach Us OS `Owner` claim/table to Diya RBAC; do not assume claim names match local roles | **Blocked pending access** / **Assumption** |
| Service-role key handling | `SUPABASE_SERVICE_ROLE_KEY` strictly server-side in FastAPI; never sent to frontend or logged | **Proposed** |
| Sarvam webhook authenticity | Mandatory `SARVAM_WEBHOOK_SECRET` HMAC-SHA256 verification in staging/prod (`401` on failure) | **Verified** |
| CSRF protection | Required if browser uses `HttpOnly` cookies; Bearer-header-only SPA calls are immune to cookie CSRF | **Proposed** |
| Distributed rate limiting | Replace in-memory `LoginRateLimiter` with Redis or DB-backed limiter for multi-worker prod | **Proposed** |
| Audit logging | Persist all admin mutations and `401`/`403` events with actor ID, action, resource, timestamp | **Proposed** |
