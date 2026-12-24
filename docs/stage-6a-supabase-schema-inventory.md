# Diya AI 2.0 — Stage 6A: Supabase Schema Inventory

**Discovery Status:** **BLOCKED — Authorized Read-Only Supabase Access Unavailable**

## Access Verification Results

- **Connected Plugins (`list_plugin_accounts`):** No Supabase plugin or MCP account is installed/signed in.
- **Environment Variables:** `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` are not set; no `.env` or `backend/.env` file exists.
- **Supabase CLI:** `supabase` CLI is not installed in `PATH`, and no `supabase/` directory or SQL migrations exist in `c:\Users\<user>\OneDrive\Desktop\diya2.0`.

## Missing Access / Artifacts Required to Complete Inventory

1. Read-only PostgreSQL connection string (or authorized Supabase MCP/CLI read-only session) for the staging/production Reach Us OS Supabase project, **OR**
2. A read-only schema export (`pg_dump --schema-only`) and list of RPCs/SQL functions.

*(No table names, SQL functions, or RPC contracts have been assumed or invented.)*
