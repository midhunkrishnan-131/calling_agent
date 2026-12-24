# Stage 7H: Performance Benchmark Report

## 1. Test Environment
- **OS:** `Windows-11-10.0.26300-SP0`
- **Python:** `3.14.7`
- **CPU Cores:** `28`
- **Mode:** Local SQLite + `MockAIProvider` + `HashingEmbeddingProvider` (1 warm-up turn before measurement)

## 2. Controlled Concurrency Benchmark (`1`, `5`, `10`, `20` Concurrent Users)

| Concurrency (`N`) | Total Wall Time (`ms`) | `p50` Latency (`ms`) | `p95` Latency (`ms`) |
| --- | --- | --- | --- |
| `1` | `4.65` | `4.50` | `4.50` |
| `5` | `23.14` | `4.56` | `4.65` |
| `10` | `46.65` | `4.60` | `4.87` |
| `20` | `94.20` | `4.64` | `5.07` |

- **Knowledge Ingestion (`kb1.txt`):** `4.65 ms`
- **RAG Avg Total Latency (`37` queries):** `0.83 ms` (`retrieval_ms`: `0.78 ms`)
- **SQLite Read (`SELECT 1`):** `1.05 ms`
- **Comparison with Stage 7E (`12` concurrent turns):** Stage 7E measured `p50=6.79 ms`, `p95=6.98 ms`; Stage 7H warm-up run measured `p50=4.60 ms`, `p95=4.87 ms` at `N=10`.
- **Caveat:** All timings use `MockAIProvider`; live Sarvam API latency is not included.
