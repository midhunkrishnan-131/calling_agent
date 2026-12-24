# Stage 7I: Capacity & Scalability Analysis

## 1. Measured Local Concurrency (`N = 1, 5, 10, 20, 30`, `MockAIProvider`)

| Concurrent Users (`N`) | Wall Time (`ms`) | `p50` (`ms`) | `p95` (`ms`) |
| --- | --- | --- | --- |
| `1` | `4.12` | `3.97` | `3.97` |
| `5` | `21.81` | `4.31` | `4.33` |
| `10` | `44.97` | `4.46` | `4.63` |
| `20` | `89.60` | `4.49` | `4.76` |
| `30` | `130.93` | `4.32` | `4.67` |

- Compared with Stage 7H (`N=10`: `p50=4.60 ms`, `p95=4.87 ms`), Stage 7I remains flat at ~`4.3–4.7 ms` per turn up to `N=30` in single-process local mock mode.

## 2. Scaling Bottlenecks & Multi-Worker Limitations
1. **SQLite Single-File Write Lock:** Concurrent heavy writes contend on SQLite file locks; production scale requires PostgreSQL/Supabase.
2. **In-Memory Shared State (Cannot Scale Multi-Worker As-Is):**
   - `LoginRateLimiter` (`app/auth/rate_limiter.py`) is per-process memory.
   - `APIMetricsCollector`, `RAGMetricsTracker`, `VoiceMetricsTracker`, `LLMObservabilityTracker`, and `RecentErrorBuffer` are per-process memory.
   - `InterruptionManager` active playback tasks are per-process memory.
3. **Local Neural Embedding Model Memory:** Loading `all-MiniLM-L6-v2` per worker multiplies RAM usage.
- **Conclusion:** Diya 2.0 is validated for **single-worker local execution**; multi-worker production requires externalized state (Redis/Postgres/Supabase).
