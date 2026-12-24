# Stage 7I: Resource Monitoring Report

## 1. Windows RSS Memory Fix (`backend/app/monitoring/system_metrics.py`)
- **Root Cause in Stage 7H:** On 64-bit Windows, `ctypes.WinDLL("kernel32").GetCurrentProcess()` defaulted to 32-bit `c_int`, truncating the `HANDLE` and causing `GetProcessMemoryInfo` to fail silently.
- **Fix Applied:** Set `kernel32.GetCurrentProcess.restype = ctypes.c_void_p`, used `K32GetProcessMemoryInfo` (with `psapi.GetProcessMemoryInfo` fallback) with explicit `argtypes`/`restype`, and returned `(None, status)` instead of `0.0` whenever unavailable.
- **Verified Output (`test_7i_resource_monitoring_windows_rss_and_explicit_unavailable` + live check):**
  - `process_memory_mb`: `18.77` (`process_memory_status: "ok"`)
  - `available_system_memory_mb`: `3053.62` (`available_memory_status: "ok"`)
  - `sqlite_ok`: `True`, `sqlite_read_latency_ms`: `0.69 ms`
