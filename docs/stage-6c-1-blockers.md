# Diya AI 2.0 — Stage 6C-1: Blockers

1. **No Authorized Supabase Connection:** Neither the Supabase MCP plugin nor a read-only PostgreSQL URL / `pg_dump --schema-only` export is available.
2. **No Reach Us OS Source Access:** Existing `supabase/functions/`, `supabase/migrations/`, and n8n workflow definitions are not in this workspace.
3. **No Live Sarvam Account Verification:** Cannot verify the live webhook authentication mechanism (`HMAC-SHA256` vs custom header) on the existing Sarvam workspace.
