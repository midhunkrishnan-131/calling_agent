# Diya AI 2.0 — Stage 7A: Retrieval Benchmark

**Dataset:** 8-document knowledge corpus, 10 in-domain queries (5 direct + 5 semantic paraphrases with minimal keyword overlap), and 2 out-of-domain queries (`mode="semantic"`).

| Metric | `HashingEmbeddingProvider` (`256d`) | `NeuralEmbeddingProvider` (`all-MiniLM-L6-v2`, `384d`) |
| --- | :---: | :---: |
| **Recall@3 (All 10)** | `0.80` | **`1.00`** |
| **Recall@5 (All 10)** | `0.90` | **`1.00`** |
| **MRR (All 10)** | `0.72` | **`1.00`** |
| **Paraphrase Recall@3 (5 queries)** | `0.60` | **`1.00`** |
| **Out-of-Domain Max Score (2 queries)** | `0.1102` | **`0.0723`** |
| **Corpus Ingestion Time (8 docs)** | `44.27 ms` | `218.90 ms` |
| **Average Query Latency** | `3.74 ms` | `24.53 ms` |
| **Peak Traced Memory (`tracemalloc`)** | `183.7 KB` | `339.29 MB` |
