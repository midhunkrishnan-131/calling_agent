# Diya AI 2.0 — Stage 6A: Integration Risk Report

**Discovery Status:** **BLOCKED — Cannot Proceed to Stage 6B Without Read-Only Discovery**

## Identified Risks & Missing Access

1. **Missing Read-Only Database Access (Blocker):** Without `pg_dump --schema-only` or an authorized read-only Supabase session, we cannot verify existing table names, foreign keys, RLS policies, or RPC contracts.
2. **Missing Edge Function & n8n Source (Blocker):** Without inspecting existing Edge Functions, we cannot confirm whether n8n or Reach Us OS frontend calls specific RPCs or webhook shapes.
3. **Auth Identity Mismatch Risk:** Local RC `v0.5.0-local-rc1` uses local Argon2id + SQLite `admin_accounts`; production will use Supabase Auth JWTs. Mapping `Owner` role claims must be verified against the live Supabase auth schema before Stage 6B.
4. **Vector Extension Availability:** Must verify whether `pgvector` is already enabled in the target Supabase project before designing additive chunk/embedding tables.

## Recommended Next Step

Provide either:
- The official **Supabase** plugin connection (read-only/MCP) or a read-only PostgreSQL URL / schema dump (`pg_dump --schema-only`), **and**
- Read-only access to the Reach Us OS `supabase/functions/` folder.
