# Diya AI 2.0 — Stage 3 Retrieval Benchmark

**Dataset:** Fixed 5-document / 5-query benchmark (`support`, `sla`, `billing`, `company`, `features`), `top_k=3`, `min_score=0.0` (raw retrieval benchmark), SQLite persistence (`SQLiteKnowledgeRepository`).

| Mode | Recall@3 | Precision@3 | MRR | Total Latency (5 queries) |
| --- | :---: | :---: | :---: | :---: |
| `keyword` | `1.00` | `1.00` | `1.00` | `4.80 ms` |
| `semantic` | `1.00` | `0.37` | `1.00` | `4.66 ms` |
| `hybrid` | `1.00` | `0.37` | `1.00` | `5.39 ms` |

## Observations

- `MRR = 1.00` across all 3 modes confirms the expected document was ranked **#1** for every benchmark query.
- `Precision@3 = 0.37` in raw `semantic`/`hybrid` with `min_score=0.0` reflects that up to 3 candidates are returned when no minimum threshold is applied; in chat (`ConversationEngine`), `retrieval_min_score=0.40` filters out low-scoring candidates.
- All measurements are local SQLite + `HashingEmbeddingProvider` benchmarks, not neural embeddings or remote vector DBs.
