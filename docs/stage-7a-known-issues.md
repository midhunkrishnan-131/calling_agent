# Diya AI 2.0 — Stage 7A: Known Issues

1. **Memory Footprint:** Loading `torch` + `all-MiniLM-L6-v2` increases traced memory to ~`339.29 MB` vs `183.7 KB` for hashing fallback.
2. **Legacy Stored Vectors:** Existing SQLite chunks created under `local-hashing-v2:256` are re-embedded on the fly during `neural` search until an explicit re-indexing migration is run.
3. **Default Config Remains `hashing`:** `EMBEDDING_PROVIDER` defaults to `"hashing"` so local tests and startup remain fast unless `"neural"` or `"auto"` is explicitly enabled.
4. **Windows Hugging Face Symlink Warning:** `huggingface_hub` logs a symlink warning on Windows without Developer Mode; caching still functions normally.
