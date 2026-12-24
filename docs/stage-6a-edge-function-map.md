# Diya AI 2.0 — Stage 6A: Edge Function & Sarvam Interaction Map

**Discovery Status:** **BLOCKED — Source Repository / Supabase Access Unavailable**

## Findings

- No `supabase/functions/` directory exists in `c:\Users\<user>\OneDrive\Desktop\diya2.0`.
- No n8n workflow definitions or live Sarvam webhook URLs are present in this workspace.

## Missing Artifacts Required

1. Read-only access to the Reach Us OS repository containing `supabase/functions/*` (specifically Diya / Sarvam / Vobiz webhook handlers).
2. Read-only list of deployed Edge Function endpoints and their expected request/response payloads so Diya 2.0's `SarvamConversationAdapter` can be mapped without breaking existing callers or n8n workflows.
