# Stage 7I.1: Long-Duration Stability Summary

## 1. Executed Wall-Clock Soak Tests

| Test | Elapsed (`s`) | Total Requests | Failures | `p50` / `p95` / `p99` (`ms`) | RSS Start -> End (`MB`) | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 5-Minute Soak | `300.18` | `5,392` | `0` | `22.90 / 48.26 / 56.55` | `89.69 -> 94.23` | **PASS** |
| 15-Minute Soak | `900.22` | `16,120` | `0` | `22.44 / 49.11 / 58.89` | `89.92 -> 90.16` | **PASS** |
| 30-Minute Soak | `-` | `-` | `-` | `-` | `-` | **SKIPPED (per user)** |

## 2. Findings
- Combined `21,512` requests executed over `20` minutes of real wall-clock time (`300.18s + 900.22s`) with **`0` failures**, **`0` DB locks**, **`0` timeouts**, and **`1` active asyncio task** throughout.
- No memory leak or latency degradation was observed (`15m` final RSS `90.16 MB` vs `89.92 MB` initial).
- All tests used `MockAIProvider` and disposable SQLite databases; live Sarvam/Vobiz/Supabase were untouched.
