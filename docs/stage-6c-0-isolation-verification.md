# Diya AI 2.0 — Stage 6C-0: Isolation Verification

## Verified Controls

1. **Git Isolation:** `v0.5.0-local-rc1` tag is immutable on `main`; active work is on `dev/stage-6c-supabase-prep`.
2. **Startup Validation (`validate_runtime_environment`):**
   - Rejects unknown `APP_ENV` or `STORAGE_BACKEND` values (`EnvironmentConfigError`).
   - Rejects `STORAGE_BACKEND=supabase` if `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, or `SUPABASE_JWT_SECRET` is missing or contains placeholder markers.
3. **No Production Credentials:** Confirmed `Settings()` defaults to `supabase_url=""`, `storage_backend="sqlite"`, `ai_provider="mock"`.
4. **Automated Tests:** Verified in `backend/tests/test_environment_isolation.py` alongside the full regression suite.
