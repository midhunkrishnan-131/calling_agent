# Stage 8: Rollback and cutover plan

## Blockers before production cutover
1. No isolated Supabase project or credentials yet; nothing has run on Supabase.
2. Schema and RLS not approved; target project (new or shared Reach Us OS) not decided.
3. **Latency.** A chat turn makes 4 to 5 database round trips, one of which reads every knowledge chunk. Calls are synchronous inside async request handlers, so a slow database stalls other requests. Measure on staging; likely fixes are non-blocking calls and caching chunks.
4. Sarvam webhook contract mismatch, transcripts held only in memory and other items from the progress audit are unchanged by this stage.
5. Vobiz is not connected.
6. Call recordings are files on the app server (`data/recordings/`). They are not copied by the migration or export tools and need their own backup, persistent disk and retention rule.

## Cutover (staging first)
1. Approve and apply `backend/sql/diya2_schema.sql`; expose the `diya2` schema.
2. Run the Stage 8 tests against a disposable project.
3. Stop the app (no writes during the copy).
4. Set the Supabase variables, run the migration with `--execute`, confirm `VERIFIED`.
5. Start the app; check `/ready` shows `supabase` and `database_ok: true`; sign in and check knowledge, prompts and history.
6. Keep the SQLite file and its backup untouched.

## Rollback
**Immediately after cutover, before new data matters:**
1. Stop the app.
2. Set `STORAGE_BACKEND=sqlite` (and `APP_ENV` as before).
3. Start the app. The SQLite database is as it was; migration only reads it.

**After real use of Supabase** (to keep what was written there):
1. Stop the app.
2. `python -m app.repositories.migrate_sqlite_to_supabase --export-to data/from_supabase.db`
3. Set `STORAGE_BACKEND=sqlite` and `SQLITE_DB_PATH=data/from_supabase.db`.
4. Start the app. Users sign in again (sessions are not exported).

The export, and that the source stays unchanged, are covered by tests. Remove the schema with `diya2_schema_drop.sql` only after exporting.
