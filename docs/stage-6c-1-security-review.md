# Diya AI 2.0 — Stage 6C-1: Security Review

**Status:** **BLOCKED — Live Configuration Not Inspected**

## Unverified Production Controls

- **Owner/Admin Role Mapping:** Cannot inspect `auth.users` metadata or Reach Us OS profile/role tables.
- **RLS Policies & Service-Role Requirements:** Cannot inspect `pg_policies` or table grants.
- **Webhook Verification Mechanism:** Cannot inspect existing Edge Functions to verify whether live Sarvam webhooks use HMAC-SHA256, custom bearer/API-key headers, or another verification method. *(Do not assume live Edge Functions use HMAC-SHA256 until verified in the actual Reach Us OS code and Sarvam account settings.)*
- **Secret Management & Database Safeguards:** Local RC `v0.5.0-local-rc1` keeps all secrets out of Git; live Supabase secret configuration could not be inspected.
