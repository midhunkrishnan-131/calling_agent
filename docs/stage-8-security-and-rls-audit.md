# Stage 8: Security and RLS audit

Verified on the local stand-in (real PostgreSQL and PostgREST with `anon`, `authenticated` and `service_role` roles). **Must be repeated on the Supabase project.**

| Check | Result |
|---|---|
| RLS enabled on all tables | 14 of 14 |
| `anon` and `authenticated` keys: select, insert, delete on every table | all denied |
| `anon` and `authenticated` keys: every function | all denied |
| RLS alone, with grants deliberately re-added to `anon` | 0 rows visible, 0 rows updatable |
| Passwords | Argon2id hashes only |
| Sessions | only the token hash stored; logout revokes |
| RBAC and CSRF on the Supabase backend | viewer write refused; write without CSRF token refused |
| Service key in `frontend/` | no reference (automated test) |
| Error text from failed requests | excludes key and row data (automated test) |

## Found and fixed during this stage
- `httpx` logged full request URLs at INFO. In Supabase mode these contain usernames and session-token hashes as filters. Those logs are now suppressed below WARNING.
- Log redaction did not cover `sb_secret_` keys or bare JWTs. Both patterns were added.

## Open items
- Supabase's own gateway, API logs and dashboard access were not tested. Supabase's API logs will record request URLs, including usernames and token hashes used as filters.
- The service-role key bypasses RLS. Keep it only in server secrets and plan rotation.
- Login rate limiting is held in memory per process, so it is not shared between instances.
- Confirm data residency and retention rules before copying accounts, transcripts and audit logs to a hosted project.
