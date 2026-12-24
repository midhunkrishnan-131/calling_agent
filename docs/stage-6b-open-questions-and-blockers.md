# Diya AI 2.0 — Stage 6B: Open Questions & Blockers

All items below are **Blocked pending access** to the live Reach Us OS Supabase project and repository:

1. **Existing Schema & Table Names:** Are Diya FAQs, documents, or call logs already stored in Supabase? What are their exact columns, constraints, and triggers?
2. **Shared Dependencies (Chris & Ancy):** Which tables, Storage buckets, and Edge Functions are shared across Diya, Chris, and Ancy?
3. **Owner Authorization & JWT Claims:** How does Reach Us OS represent `Owner` vs `Admin` vs `Viewer` in Supabase Auth (`app_metadata`, `user_metadata`, or a `profiles` table)?
4. **Edge Functions & n8n Workflows:** Which Edge Functions handle Sarvam/Vobiz webhooks today, and what payloads do n8n workflows expect?
5. **`pgvector` Extension:** Is `pgvector` already enabled in the target Supabase PostgreSQL database?
6. **Sarvam Workspace IDs:** What are the staging/production `org_id`, `workspace_id`, `app_id`, and `agent_id` values?

## Explicit Approval Gates Required Before Implementation

- **Gate 1:** Approval of read-only Stage 6A access (Supabase MCP / `pg_dump --schema-only` + Reach Us OS `supabase/` source).
- **Gate 2:** Approval of additive Supabase schema DDL (if new tables are needed).
- **Gate 3:** Approval before any staging Sarvam webhook URL cutover.
