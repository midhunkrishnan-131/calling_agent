# Stage 8: Data migration report

**Run against a local stand-in (PostgreSQL 17.6 + PostgREST 16.8), not Supabase.** No Supabase project was contacted.

## Result, from the real local database
| Table | SQLite | Target | Missing | Differs |
|---|---:|---:|---:|---:|
| admin_accounts | 1 | 1 | 0 | 0 |
| knowledge_documents | 1 | 1 | 0 | 0 |
| knowledge_chunks | 1 | 1 | 0 | 0 |
| faqs | 1 | 1 | 0 | 0 |
| prompt_versions | 2 | 2 | 0 | 0 |
| conversation_messages | 100 | 100 | 0 | 0 |
| evaluation_datasets | 1 | 1 | 0 | 0 |
| evaluation_runs | 0 | 0 | 0 | 0 |
| unanswered_questions | 4137 | 4137 | 0 | 0 |
| voice_simulations | 827 | 827 | 0 | 0 |
| voice_events | 830 | 830 | 0 | 0 |
| audit_logs | 16 | 16 | 0 | 0 |
| app_settings | 0 | 0 | 0 | 0 |

`admin_sessions` is not migrated; users sign in again.

- A second run produced the same counts (no duplicates).
- Foreign keys are enforced by the target database, and the source backup passed `foreign_key_check`.
- The source database had the same checksum before and after.
- Export back to a new SQLite file returned the same counts and passed integrity and foreign-key checks.

## Before the real migration
- **Decide what to copy.** The 4137 unanswered questions and 827 voice simulations look like accumulated test-run data. The tool copies everything; clean a copy of the database first if they should not go.
- **Migrate before the app first starts on Supabase.** Startup seeds a default prompt and evaluation dataset, which the tool would then report as conflicts.

## Commands (from `backend/`)
```
python -m app.repositories.migrate_sqlite_to_supabase              # dry run, no network
python -m app.repositories.migrate_sqlite_to_supabase --execute    # copy and verify
```
`--execute` requires `STORAGE_BACKEND=supabase` and refuses `APP_ENV=production`. Every run takes a verified backup first. Rows that already exist with different content stop the run before anything is written, unless `--overwrite` is given.
