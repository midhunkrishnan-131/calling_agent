# Diya AI 2.0 — Stage 6A: RLS & Security Analysis

**Discovery Status:** **BLOCKED — Authorized Read-Only Supabase Access Unavailable**

## What Could Not Be Inspected

- Existing `pg_policies` RLS definitions across Reach Us OS tables.
- Existing Supabase Auth user metadata, JWT claims, and `Owner` authorization checks.
- Existing Storage bucket policies (`storage.buckets` / `storage.objects`).

## Required Read-Only Inspection Once Access Is Provided

1. Query `pg_policies` (read-only) to verify whether `Owner` vs `Admin` vs `Viewer` roles are enforced via JWT claims or a profile/role table.
2. Confirm whether `service_role` is used by Edge Functions and ensure Diya 2.0's FastAPI backend respects existing RLS boundaries rather than bypassing them.
3. Verify storage bucket ACLs before mapping `KnowledgeRepository` file uploads.
