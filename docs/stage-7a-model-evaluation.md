# Diya AI 2.0 — Stage 7A: Model Evaluation

## Selected Model

- **Model:** `sentence-transformers/all-MiniLM-L6-v2`
- **Dimensions:** `384`
- **Runtime Dependencies:** `sentence-transformers 6.3.0`, `torch 2.16.0`, `transformers 5.27.1` (verified on Python 3.14.7 Windows).

## Why `all-MiniLM-L6-v2`

- Compact 384-dimensional dense vectors, fast CPU inference (`24.53 ms` avg query latency), strong paraphrase accuracy (`1.00` Recall@3 on paraphrase queries vs `0.60` for hashing), and clean offline loading via `local_files_only=True`.
