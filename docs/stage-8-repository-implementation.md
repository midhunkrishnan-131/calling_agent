# Stage 8: Repository implementation

## Design
- `app/repositories/supabase_client.py`: small client for Supabase's REST API (PostgREST) over `httpx`, which the project already depends on. **No new dependency**, so the CPU-only `Dockerfile` is unchanged.
- `app/repositories/supabase_repositories.py`: knowledge, prompt, session, evaluation, settings, auth and call-state repositories with the same methods as the SQLite ones. They reuse the SQLite row-to-model converters.
- `app/repositories/factory.py`: picks SQLite or Supabase from `STORAGE_BACKEND` and applies the fail-closed environment guard.

## Wiring
The knowledge, conversation, evaluation, auth and voice services use the factory. So does the Sarvam webhook adapter, which built its own SQLite prompt repository and would otherwise have ignored prompts saved in Supabase.

## Behaviour
- No API response schema changed.
- Reads page past Supabase's 1000-row limit.
- Storage failures return HTTP 503 `STORAGE_UNAVAILABLE`. Error messages hold only the HTTP status, error code and table name.
- `GET /ready`, monitoring and alerts check Supabase with a real read. The dashboard shows which storage is in use.
- `SUPABASE_URL` must be `https` (plain `http` is accepted only for localhost).
- New-style `sb_secret_` keys and legacy JWT service keys are both supported.

## Configuration
```
APP_ENV=isolated_dev            # or staging
STORAGE_BACKEND=supabase
SUPABASE_URL=...
SUPABASE_SERVICE_ROLE_KEY=...   # server only
SUPABASE_JWT_SECRET=...         # required by the startup guard; not otherwise used
```
`SUPABASE_ANON_KEY` is not used. `STORAGE_BACKEND=supabase` remains blocked when `APP_ENV=development`. SQLite stays the default.

## Accounts
The owner bootstrap variables work only in `development`, so they cannot create the first Supabase owner. Accounts arrive through the data migration. A project started without migrating has no accounts.
