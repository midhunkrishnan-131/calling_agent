# Diya AI 2.0 — Local Performance Test Report (Phase 11)

**Status:** **PASS** (Local mock/dev measurements only — **not** representative of live Sarvam AI, Vobiz, or production database latency).

## Measured Local Metrics (Uvicorn on `127.0.0.1:8012`)

| Operation | Measured Result |
| --- | --- |
| `GET /health` (20 sequential requests) | Median `5.64 ms`, Max `6.50 ms` |
| `POST /api/v1/knowledge/search` hybrid (20 requests) | Median `6.31 ms`, Max `8.71 ms` |
| `POST /api/v1/diya/chat` (10 concurrent requests) | Total wall time `79.89 ms`, Error rate `0%` (`0/10` errors) |
| PDF ingestion & chunking (`v1.pdf`) | `9.76 ms` |
| DOCX ingestion & chunking (`v1.docx`) | `41.38 ms` |
| Large TXT ingestion (~24.6 KB, >10 chunks) | `41.87 ms` |
| Client test process peak traced memory (`tracemalloc`) | `6075.2 KB` |
