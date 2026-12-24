# Diya AI 2.0 — Stage 7B: 100-Query Benchmark Report

**Dataset:** `100` queries (`50` in-domain + `20` semantic paraphrases + `10` follow-up queries = `80` positive; `20` out-of-domain queries) across a `10`-document corpus in SQLite.

| Configuration | Recall@3 | Recall@5 | Precision@3 | MRR | OOD Rejected | Avg Latency |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| `HASHING_HYBRID` | `0.900` | `0.938` | `0.300` | `0.877` | `20/20` | `5.06 ms` |
| `HASHING_RRF` | `0.900` | `0.938` | `0.300` | `0.871` | `20/20` | `5.11 ms` |
| `NEURAL_HYBRID` (`all-MiniLM-L6-v2`) | **`1.000`** | **`1.000`** | **`0.333`** | **`0.994`** | **`20/20`** | `26.28 ms` |
| `NEURAL_RRF` (`all-MiniLM-L6-v2`) | **`1.000`** | **`1.000`** | **`0.333`** | `0.988` | **`20/20`** | `26.46 ms` |
| `NEURAL_RRF + SafeFallbackReranker` (fallback active) | **`1.000`** | **`1.000`** | **`0.333`** | **`0.994`** | **`20/20`** | `33.57 ms` |

- **Peak Traced Memory (`tracemalloc`):** `338.83 MB` (with `all-MiniLM-L6-v2` loaded).
