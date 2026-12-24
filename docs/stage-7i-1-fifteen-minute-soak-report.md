# Stage 7I.1: Fifteen-Minute Wall-Clock Soak Test Report

## 1. Execution Metadata
- **Start UTC:** `2026-12-21T12:03:09.407922+00:00`
- **End UTC:** `2026-12-21T12:18:09.628674+00:00`
- **Elapsed Duration:** `900.22 s` (target: `900 s`)
- **Configuration:** Disposable SQLite DB, `MockAIProvider`, `HashingEmbeddingProvider`, mixed Auth + Knowledge Search + Chat + Evaluation + Monitoring + Voice Simulation workload.

## 2. Summary Results
- **Total Requests:** `16,120` (`16,120` succeeded, `0` failed, `0.0%` error rate)
- **Throughput:** `17.91 req/s`
- **Latency:** `p50 = 22.44 ms`, `p95 = 49.11 ms`, `p99 = 58.89 ms`
- **Provider Timeouts / DB Locks:** `0` / `0`
- **Active Asyncio Tasks:** `1` throughout (zero background task accumulation)

## 3. Key Interval Measurements

| Sample | Elapsed (`s`) | RSS (`MB`) | CPU (`%`) | Avail RAM (`MB`) | Requests | `p50` / `p95` / `p99` (`ms`) |
| --- | --- | --- | --- | --- | --- | --- |
| `initial` | `0.0` | `89.92` | `3.67` | `4342.95` | `0` | `0 / 0 / 0` |
| `t+180s` | `180.44` | `93.92` | `4.46` | `4295.24` | `3250` | `22.17 / 46.15 / 54.58` |
| `t+360s` | `360.89` | `93.17` | `3.24` | `4710.77` | `6494` | `22.24 / 46.16 / 54.50` |
| `t+541s` | `541.41` | `89.73` | `0.00` | `4787.71` | `9739` | `22.26 / 46.50 / 55.03` |
| `t+721s` | `721.67` | `90.18` | `3.42` | `4408.71` | `12974` | `22.34 / 46.97 / 55.50` |
| `final` | `900.22` | `90.16` | `0.18` | `4142.43` | `16120` | `22.44 / 49.11 / 58.89` |

## 4. Stability Analysis
- Process RSS remained flat (`89.92 MB` initial -> `93.95 MB` peak -> `90.16 MB` final, `+0.24 MB` net change over 15 minutes).
- Latency remained flat (`p50` ~`22.0–22.4 ms`, `p95` ~`46.1–49.1 ms`) across all 16,120 requests.
