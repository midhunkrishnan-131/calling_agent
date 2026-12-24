# Stage 7J: CPU-Only Docker Image Size Comparison

| Image Tag | Build Type | Total Size | Reduction |
| --- | --- | --- | --- |
| `diya20-diya-backend:latest` | Default PyPI `torch` (with CUDA/cuBLAS/cuDNN/triton) | `10.2 GB` | Baseline |
| `diya20-diya-backend:cpu-opt` | CPU-only `torch-2.16.0+cpu` (`--no-cache` build) | `2.43 GB` | **`-7.77 GB` (`76.2%` smaller)** |

## Notes
- Build time from scratch (`docker build --no-cache -t diya20-diya-backend:cpu-opt .`): `4m 39s`.
- No NVIDIA CUDA or cuDNN libraries were downloaded or bundled into `diya20-diya-backend:cpu-opt`.
