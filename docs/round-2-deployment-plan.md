# Diya AI 2.0 — Round 2 Deployment Plan

## 1. Environment Separation

| Environment | Purpose | AI / Voice | Database |
| --- | --- | --- | --- |
| **Local (`development`)** | Unit & mock integration tests | `MockAIProvider` / `MockSarvamProvider` | Local JSON stores (`backend/data/`) |
| **Staging (`staging`)** | Pre-prod QA with staging Sarvam agent | Staging Sarvam agent + test DID | Staging Supabase project |
| **Production (`production`)** | Live customer voice & admin ops | Production Sarvam + Vobiz | Production Supabase project |

## 2. Secret Management

- Store all secrets (`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `SARVAM_API_KEY`, `SARVAM_WEBHOOK_SECRET`) in the platform's secret manager (never in Git, `.env` committed files, or frontend bundles).
- Fail startup in `staging`/`production` if required auth or webhook secrets are missing.

## 3. Deployment & Health Checks

- **Containerization:** Package `backend/` with Python 3.12+ slim image, running Uvicorn/Gunicorn workers behind a TLS-terminating reverse proxy.
- **Health Probes:**
  - Liveness: `GET /health` (process alive).
  - Readiness: `GET /health/ready` (verifies Supabase connectivity and required config).
- **Deployment Strategy:** Blue/Green or Canary rollout in staging first, running smoke tests (`pytest` + `/health/ready` + signed mock webhook check) before shifting traffic.

## 4. Rollback & Backup Strategy

- **Instant Rollback:**
  - Repoint Sarvam webhook URLs back to the preserved Supabase Edge Functions if error rate > 1% or p95 latency breaches SLA.
  - Keep previous container image tag ready for immediate redeploy.
- **Backups:**
  - Enable automated daily Supabase PostgreSQL point-in-time recovery (PITR) / snapshots before any additive migration.
  - Retain versioned snapshots of `PromptConfig` and `KnowledgeDocument` history.
