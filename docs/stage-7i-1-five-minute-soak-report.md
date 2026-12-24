# Stage 7I.1: Five-Minute Wall-Clock Soak Test Report

## 1. Execution Metadata
- **Start UTC:** `2026-12-21T11:57:58.922869+00:00`
- **End UTC:** `2026-12-21T12:02:59.101356+00:00`
- **Elapsed Duration:** `300.18 s` (target: `300 s`)
- **Configuration:** Disposable SQLite DB, `MockAIProvider`, `HashingEmbeddingProvider`, mixed Auth + Knowledge Search + Chat + Evaluation + Monitoring + Voice Simulation workload.

## 2. Summary Results
- **Total Requests:** `5,392` (`5,392` succeeded, `0` failed, `0.0%` error rate)
- **Throughput:** `17.96 req/s`
- **Latency:** `p50 = 22.90 ms`, `p95 = 48.26 ms`, `p99 = 56.55 ms`
- **Provider Timeouts / DB Locks:** `0` / `0`
- **Active Asyncio Tasks:** `1` throughout (zero background task accumulation)

## 3. Interval Measurements

| Sample | Elapsed (`s`) | RSS (`MB`) | CPU (`%`) | Avail RAM (`MB`) | SQLite (`bytes`) | Requests | `p50` / `p95` / `p99` (`ms`) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `initial` | `0.0` | `89.69` | `5.53` | `3400.87` | `143360` | `0` | `0 / 0 / 0` |
| `t+60s` | `60.12` | `93.92` | `3.58` | `3397.71` | `143360` | `1086` | `22.15 / 48.42 / 58.05` |
| `t+120s` | `120.18` | `94.05` | `3.45` | `3424.74` | `143360` | `2163` | `22.26 / 48.28 / 56.41` |
| `t+180s` | `180.20` | `94.02` | `5.25` | `3493.30` | `143360` | `3239` | `22.64 / 49.27 / 58.54` |
| `t+240s` | `240.32` | `94.09` | `3.54` | `4403.05` | `143360` | `4321` | `22.79 / 48.38 / 57.37` |
| `final` | `300.18` | `94.23` | `0.19` | `4335.25` | `143360` | `5392` | `22.90 / 48.26 / 56.55` |
