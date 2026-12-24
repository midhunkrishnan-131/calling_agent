# Stage 7J: Environment Separation & Variable Classification

## 1. Environment Templates
- **Local Development:** [backend/.env.example](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/backend/.env.example) (`APP_ENV=development`, `STORAGE_BACKEND=sqlite`, `AI_PROVIDER=mock`, `COOKIE_SECURE=false`)
- **Isolated Staging:** [backend/.env.isolated.example](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/backend/.env.isolated.example) (`APP_ENV=isolated_dev`)
- **Production Template (Disabled):** [backend/.env.production.example](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/backend/.env.production.example) (`APP_ENV=production`, `STORAGE_BACKEND=supabase`, `AI_PROVIDER=sarvam_chat`, `COOKIE_SECURE=true`, empty secret placeholders).

## 2. Variable Classification
- **Required (all):** `APP_NAME`, `APP_ENV`, `STORAGE_BACKEND`, `AI_PROVIDER`
- **Development-only:** `LOCAL_OWNER_BOOTSTRAP_*`, `COOKIE_SECURE=false`, `DEBUG=true`
- **Staging/Production-only:** `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `SARVAM_API_KEY`, `SARVAM_WEBHOOK_SECRET`, `COOKIE_SECURE=true`
- **Optional:** `LOG_LEVEL`, `CHUNK_SIZE`, `RETRIEVAL_TOP_K`, `EMBEDDING_PROVIDER`, `LLM_TIMEOUT_SECONDS`

Startup validation (`validate_runtime_environment` in `backend/app/core/config.py`) fails closed if `STORAGE_BACKEND=supabase` in `development` or with placeholder/missing secrets.
