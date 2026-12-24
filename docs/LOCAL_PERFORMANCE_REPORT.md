# Diya AI 2.0 — Local Performance Report

**Hardware & OS Conditions:**
- **OS:** Microsoft Windows 11 Home
- **CPU:** Intel(R) Core(TM) i7-14700HX
- **RAM:** 15.7 GB
- **Runtime:** Python 3.14.7, Uvicorn + SQLite (`MockAIProvider`, local `HashingEmbeddingProvider`)

> [!NOTE]
> All metrics below are local mock/SQLite measurements and do **not** represent live Sarvam AI, Vobiz, or Supabase network latencies.

## Measured Local Metrics

| Metric | Observed Measurement |
| --- | --- |
| Backend startup time (Uvicorn + SQLite init) | `1157.6 ms` |
| `GET /health` median latency (15 reqs) | `2.66 ms` |
| `GET /api/v1/diya/status` median latency (15 reqs) | `4.48 ms` |
| `POST /api/v1/knowledge/search` hybrid median latency (15 reqs) | `5.01 ms` |
| `POST /api/v1/diya/chat` median latency (15 reqs) | `7.79 ms` |
| Document upload & indexing (`perf_doc.txt`) | `10.62 ms` |
| 10 concurrent `/api/v1/diya/chat` requests | `77.99 ms` total, `0` errors |
| Uvicorn server RSS memory (`tasklist`) | `4.1 MB` (initial idle/light load) |
| Full backend restart persistence | **PASS** (documents & sessions survived) |
