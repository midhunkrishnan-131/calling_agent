# Stage 7E: Performance Report

## 1. Measured Local Benchmarks (Offline / Mock Provider)
Measured on Windows (`Python 3.14.7`, SQLite local storage, `HashingEmbeddingProvider`, `MockAIProvider`, 12 concurrent sessions):

| Metric | Measured Result | Scope |
| --- | --- | --- |
| Retrieval Avg Latency | `2.02 ms` | Local hybrid search (`min_score=0.0`) |
| Concurrent Conversation `p50` | `6.79 ms` | 12 concurrent `asyncio.gather` turns |
| Concurrent Conversation `p95` | `6.98 ms` | 12 concurrent `asyncio.gather` turns |
| Peak Traced Memory | `66.0 KB` (`tracemalloc`) | During 12 concurrent mock conversation turns |
| Full `pytest` Suite (`81` tests) | `18.56s` | Includes Playwright browser E2E + unit/integration tests |

## 2. Reliability & Failure Verification
- **Simultaneous retrieval:** 10 concurrent `retriever.search` calls via `asyncio.to_thread` passed (`test_stage7e_performance_and_reliability`).
- **SQLite backup & restore:** `sqlite3.Connection.backup()` verified non-empty `knowledge_documents` restoration.
- **Provider failure simulation:** Timeout, 401/403 auth, 429 rate-limit, 5xx unavailable, and malformed responses verified in `test_stage7c_llm_provider.py` and `test_stage3_benchmarks_and_failures.py`.

## 3. Limitations
- Timings reflect local SQLite + `MockAIProvider`; live Sarvam Chat network/inference latency (`p50`/`p95`, TTFT) is **not tested** without `SARVAM_API_KEY`.
