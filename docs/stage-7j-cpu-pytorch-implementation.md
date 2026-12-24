# Stage 7J: CPU-Only PyTorch Implementation

## 1. Change Summary
Modified **[Dockerfile](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/Dockerfile)** only; **[backend/requirements.txt](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/backend/requirements.txt)** remains completely unchanged.

## 2. Mechanism Preventing CUDA Wheel Replacement
In the `builder` stage (`python:3.12-slim`):
1. Installed `torch` from PyTorch's official CPU index (`https://download.pytorch.org/whl/cpu`) -> `torch-2.16.0+cpu` (`223.0 MB`).
2. Wrote the exact installed version (`torch==2.16.0+cpu`) into `/tmp/torch-cpu.txt`.
3. Installed `backend/requirements.txt` with `--extra-index-url https://download.pytorch.org/whl/cpu -c /tmp/torch-cpu.txt` so `pip` cannot replace `2.16.0+cpu` with a CUDA wheel.
4. Verified `pip check` (`No broken requirements found.`) and `assert not torch.cuda.is_available()` inside the build.
