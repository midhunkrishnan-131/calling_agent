# Stage 8: Test report

After Stage 8, call records and leads were added: full suite **149 passed, 2 skipped**; Stage 8 file against the real stand-in **25 passed**. The figures below are from Stage 8 itself.

| Run | Result |
|---|---|
| Full suite, default (fake Supabase) | **137 passed, 2 skipped** |
| Stage 8 file against real PostgreSQL 17.6 + PostgREST 16.8 | **24 passed** |
| `pip check` | no broken requirements |
| Browser pass on the Supabase backend (local stand-in) | all 10 pages, document upload, `/ready` and monitoring; no console errors, no HTTP 4xx/5xx after sign-in |

The 115 tests that existed before this stage all pass. Stage 8 adds 24, of which the 2 key-denial tests need a real database and are skipped by default.

## Coverage
Repository operations and cascades, row-cap paging, timeouts and connection, auth and server errors, HTTPS enforcement, startup guard, end-to-end API flow, outage behaviour, migration, re-run, conflict stop, rollback export, key denial.

## Running against a real project
Use a **disposable** project: the tests delete all data in `diya2`.
```
DIYA_TEST_POSTGREST_URL=...  DIYA_TEST_SERVICE_KEY=...  DIYA_TEST_ANON_KEY=...  DIYA_TEST_AUTHENTICATED_KEY=...
pytest tests/test_stage8_supabase_integration.py
```

## Not tested
A hosted Supabase project, network latency or load, concurrent writers, and a Docker image build.
