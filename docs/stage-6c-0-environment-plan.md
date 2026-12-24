# Diya AI 2.0 — Stage 6C-0: Isolated Development Environment Plan

## Branch & Release Preservation

- **Preserved Release Candidate:** Tagged `v0.5.0-local-rc1` on `main` branch.
- **Isolated Development Branch:** `dev/stage-6c-supabase-prep` (branched from `v0.5.0-local-rc1`).

## Environment Separation

| Environment | `APP_ENV` | `STORAGE_BACKEND` | AI / Voice | Template |
| --- | --- | --- | --- | --- |
| Local SQLite RC | `development` | `sqlite` (`data/diya_local.db`) | `mock` | `backend/.env.example` |
| Isolated Dev | `isolated_dev` | `sqlite` (`data/diya_isolated_dev.db`) or isolated dev Supabase (when approved) | `mock` | `backend/.env.isolated.example` |
| Production | `production` | `supabase` (requires Stage 6A/6B approval) | Live Sarvam/Vobiz | Secret Manager only |
