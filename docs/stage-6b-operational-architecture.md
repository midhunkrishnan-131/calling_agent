# Diya AI 2.0 — Stage 6B: Operational Architecture

| Area | Design | Label |
| --- | --- | --- |
| **Logging** | Single-line structured JSON logs (`diya.*` hierarchy), never logging secrets or auth headers | **Verified** |
| **Health Checks** | `GET /health` (liveness, **Verified**) + `GET /health/ready` (readiness checking Supabase & Sarvam config, **Proposed**) | **Verified** / **Proposed** |
| **Monitoring & Error Tracking** | Track API p50/p95 latency, 5xx rates, Sarvam timeouts, call outcomes (`on_end`), and retrieval fallback rates | **Proposed** |
| **Deployment & Scaling** | Containerized FastAPI behind TLS reverse proxy; horizontal workers require Redis/DB-backed rate limiter & deduplicator | **Proposed** |
| **Backups** | Automated daily Supabase PostgreSQL PITR snapshots + versioned `PromptConfig` & `KnowledgeDocument` history | **Proposed** |
| **Recovery** | Blue/Green container rollback + instant Sarvam webhook revert to preserved Supabase Edge Functions | **Proposed** |
