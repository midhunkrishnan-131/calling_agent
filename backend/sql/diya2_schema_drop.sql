-- Removes everything diya2_schema.sql created, INCLUDING ALL DATA in it.
-- Export first: python -m app.repositories.migrate_sqlite_to_supabase --export-to <new file>
-- Also remove "diya2" from Project Settings > API > Exposed schemas.
drop schema diya2 cascade;
notify pgrst, 'reload schema';
