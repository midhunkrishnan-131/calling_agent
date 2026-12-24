# Stage 8: Supabase schema and Row Level Security

Status: **for review. Not applied to any Supabase project.**
Scripts: [`backend/sql/diya2_schema.sql`](../backend/sql/diya2_schema.sql) (apply) and [`backend/sql/diya2_schema_drop.sql`](../backend/sql/diya2_schema_drop.sql) (remove).

## Target project
No Supabase credentials were available, so no project was inspected. We do not know yet whether the target is the shared Reach Us OS project or a fresh one.

The design is safe for either: everything lives in a new Postgres schema, `diya2`. No existing table, policy, function or Edge Function is read or changed. The script fails without changing anything if `diya2` already exists. An isolated project is still required for the first application.

If the target turns out to be shared, review these before applying: whether Diya 2.0 should use the existing Reach Us OS tables instead (that would need a new mapping and is not done here), and the effect of adding `diya2` to the project's exposed API schemas.

## Table mapping (14 original tables, plus `call_records`)
Column names are identical to SQLite. Type changes: ISO-text timestamps become `timestamptz`, `*_json` text becomes `jsonb`, 0/1 flags become `boolean`, autoincrement ids become identity columns.

| SQLite table | Supabase table | Key | Notes |
|---|---|---|---|
| admin_accounts | diya2.admin_accounts | account_id | unique username, email |
| admin_sessions | diya2.admin_sessions | token_hash | cascades from account; not migrated |
| audit_logs | diya2.audit_logs | log_id | |
| knowledge_documents | diya2.knowledge_documents | document_id | unique content_hash |
| knowledge_chunks | diya2.knowledge_chunks | chunk_id | cascades from document |
| faqs | diya2.faqs | faq_id | |
| prompt_versions | diya2.prompt_versions | version_id | new: at most one active row |
| conversation_messages | diya2.conversation_messages | message_id | |
| evaluation_datasets | diya2.evaluation_datasets | dataset_id | |
| evaluation_runs | diya2.evaluation_runs | run_id | |
| unanswered_questions | diya2.unanswered_questions | question_id | |
| app_settings | diya2.app_settings | setting_key | |
| voice_simulations | diya2.voice_simulations | session_id | |
| voice_events | diya2.voice_events | event_id | new `seq` column replaces SQLite rowid ordering; cascades from session |
| call_records | diya2.call_records | call_id | added after Stage 8: calls, transcripts, lead status. Recording audio is **not** in Supabase; files stay on the app server's disk |

## Functions
Writes that need one transaction: `save_knowledge_document`, `save_prompt`, `append_turn`. Migration helper: `reset_identity_sequences`. All are `security invoker` with an empty `search_path`.

## Security model
- Only the server's `service_role` key has access.
- `public`, `anon` and `authenticated` have every privilege on the schema, tables, sequences and functions revoked.
- RLS is enabled on all 15 tables with **no policies**, so a role that is granted access by mistake still sees no rows.

## Vector search: stays in the application
`pgvector` is not used. The retriever scores chunks in Python (hybrid keyword and embedding), and moving it would change retrieval behaviour. Embeddings are stored as `jsonb`. Revisit when the knowledge base is large enough that reading all chunks per question is too slow.

## How to apply (after approval)
1. Run `diya2_schema.sql` in the SQL editor of the isolated project.
2. Add `diya2` under Project Settings > API > Exposed schemas.
