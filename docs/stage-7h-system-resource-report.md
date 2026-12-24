# Stage 7H: System Resource Report

## 1. Cross-Platform Local Monitor (`SystemResourceMonitor`)
Collects:
- `cpu_percent`, `cpu_cores` (`28` on test machine)
- `process_memory_mb`, `available_system_memory_mb` (`2614.12 MB` measured during benchmark)
- `thread_count`
- `sqlite_ok`, `sqlite_file_size_bytes` (`159744` bytes in benchmark DB), `sqlite_read_latency_ms` (`1.05 ms` measured)
- `startup_ms`

## 2. Known Windows Observation
- On Windows without `psutil`, `ctypes.windll.psapi.GetProcessMemoryInfo` can return `0.0` in some Python 3.14 environments if `psapi` is not pre-loaded via `WinDLL("psapi")` or `K32GetProcessMemoryInfo` in `kernel32`. `available_system_memory_mb` via `GlobalMemoryStatusEx` works reliably.
