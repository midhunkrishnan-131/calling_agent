# Diya AI 2.0 — Stage 6C-0: Secret Management

## Rules Enforced

1. `.gitignore` excludes `.env`, `backend/.env`, `*.local`, `backend/data/*.db*`, and `backend/data/*.json`.
2. `backend/.env.example` and `backend/.env.isolated.example` contain **placeholders only** (verified by `test_env_templates_contain_no_real_secrets`).
3. `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `SARVAM_API_KEY`, and `SARVAM_WEBHOOK_SECRET` are never exposed in `frontend/` or logged by `app/core/logging.py`.
4. Local Owner bootstrap continues to use `python -m app.auth.bootstrap` without hardcoded passwords.
