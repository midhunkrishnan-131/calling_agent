# Stage 7J: Docker CUDA Dependency Investigation & Impact Analysis

## 1. Root Cause: Why CUDA Packages Are Downloaded
- `backend/requirements.txt` includes `sentence-transformers>=3.0.0,<7.0.0`.
- `sentence-transformers` (`6.3.0`) requires `torch` (`2.16.0`).
- On Linux (`python:3.12-slim` inside Docker), running `pip install -r requirements.txt` against standard PyPI (`https://pypi.org/simple`) resolves `torch` to the default **Linux CUDA wheel**, which pulls `nvidia-cublas-cu12`, `nvidia-cudnn-cu12`, `nvidia-cuda-nvrtc-cu12`, `triton`, and related GPU runtime libraries (~2.5–3.5 GB+ unpacked).

## 2. Is GPU / CUDA Required by Diya AI 2.0?
- **No.** Verified in `backend/app/core/config.py` and `backend/app/knowledge/embeddings.py`:
  - `Settings.embedding_provider` defaults to `"hashing"` (pure Python, zero PyTorch usage).
  - `Settings.embedding_device` defaults to `"cpu"`.
  - `NeuralEmbeddingProvider` passes `device=self.device` (`"cpu"`) to `SentenceTransformer(...)`.

## 3. CPU-Only PyTorch Compatibility & Size Comparison
- **Proposed Change (Docker build only — `backend/requirements.txt` stays unchanged):**
  Install CPU-only `torch` from PyTorch's official CPU index in `Dockerfile` before `requirements.txt`:
  ```dockerfile
  RUN python -m venv /opt/venv && \
      /opt/venv/bin/pip install --no-cache-dir --upgrade pip && \
      /opt/venv/bin/pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
      /opt/venv/bin/pip install --no-cache-dir -r /build/requirements.txt
  ```
- **Estimated Size Impact:**
  - **Current (PyPI default Linux `torch` + CUDA):** ~3.5–5.0 GB total image size (includes `nvidia-cublas-cu12`, `nvidia-cudnn-cu12`, `triton`, etc.).
  - **Proposed (CPU-only `torch` wheel):** ~800 MB–1.3 GB total image size (removes ~2.5–3.5 GB of unused NVIDIA CUDA libraries; exact final size measured after Docker build completes).
- **Functional Impact:** Zero loss of AI/RAG functionality. `HashingEmbeddingProvider`, `NeuralEmbeddingProvider` (`all-MiniLM-L6-v2` on `cpu`), `CrossEncoderReranker` (on `cpu`), and all 111 tests remain fully supported.

## 4. Status
No files (`backend/requirements.txt` or `Dockerfile`) were modified yet, awaiting your approval to apply the CPU-only PyTorch wheel update to `Dockerfile` and re-run the 111-test suite.
