"""Cross-platform local process, CPU, memory, and SQLite resource monitor."""

import ctypes
import os
import sqlite3
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple


def _get_process_memory_mb() -> Tuple[Optional[float], str]:
    """Return (resident_mb, status). Never silently returns 0.0 when unavailable."""
    if sys.platform == "win32":
        try:
            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", ctypes.c_ulong),
                    ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = PROCESS_MEMORY_COUNTERS()
            pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            handle = kernel32.GetCurrentProcess()
            func = getattr(kernel32, "K32GetProcessMemoryInfo", None)
            if func is None:
                psapi = ctypes.WinDLL("psapi", use_last_error=True)
                func = psapi.GetProcessMemoryInfo
            func.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), ctypes.c_ulong]
            func.restype = ctypes.c_bool
            if func(handle, ctypes.byref(pmc), pmc.cb):
                return round(pmc.WorkingSetSize / (1024 * 1024), 2), "ok"
            return None, "unavailable_win32_error"
        except Exception:
            return None, "unavailable_exception"
    return None, "unsupported_platform"


def _get_available_system_memory_mb() -> Tuple[Optional[float], str]:
    """Return (available_ram_mb, status) on Windows."""
    if sys.platform == "win32":
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            if kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return round(stat.ullAvailPhys / (1024 * 1024), 2), "ok"
            return None, "unavailable_win32_error"
        except Exception:
            return None, "unavailable_exception"
    return None, "unsupported_platform"


class SystemResourceMonitor:
    """Collects local process CPU/memory, thread count, and SQLite latency/file size."""

    def __init__(self, startup_ms: float = 0.0) -> None:
        self.startup_ms = round(startup_ms, 2)
        self._last_wall = time.perf_counter()
        self._last_cpu = time.process_time()

    def snapshot(
        self,
        sqlite_db_path: str,
        remote_check: Optional[Callable[[], Tuple[bool, float]]] = None,
    ) -> Dict[str, Any]:
        """Pass remote_check when the database is not the local SQLite file."""
        now_wall = time.perf_counter()
        now_cpu = time.process_time()
        dt_wall = max(0.001, now_wall - self._last_wall)
        dt_cpu = max(0.0, now_cpu - self._last_cpu)
        cpu_count = os.cpu_count() or 1
        cpu_pct = round(min(100.0, (dt_cpu / (dt_wall * cpu_count)) * 100.0), 2)
        self._last_wall = now_wall
        self._last_cpu = now_cpu

        proc_mem_mb, proc_mem_status = _get_process_memory_mb()
        avail_mem_mb, avail_mem_status = _get_available_system_memory_mb()

        db_file = Path(sqlite_db_path)
        db_size_bytes = db_file.stat().st_size if db_file.exists() else 0
        db_read_ms = 0.0
        db_ok = False
        if remote_check is not None:
            db_size_bytes = 0
            db_ok, db_read_ms = remote_check()
        elif db_file.exists():
            t0 = time.perf_counter()
            try:
                with sqlite3.connect(str(db_file), timeout=2.0) as conn:
                    conn.execute("SELECT 1").fetchone()
                db_ok = True
                db_read_ms = round((time.perf_counter() - t0) * 1000, 2)
            except Exception:
                db_ok = False

        return {
            "cpu_percent": cpu_pct,
            "cpu_cores": cpu_count,
            "process_memory_mb": proc_mem_mb,
            "process_memory_status": proc_mem_status,
            "available_system_memory_mb": avail_mem_mb,
            "available_memory_status": avail_mem_status,
            "thread_count": threading.active_count(),
            "database_backend": "supabase" if remote_check else "sqlite",
            "database_ok": db_ok,
            "database_read_latency_ms": db_read_ms,
            "sqlite_ok": None if remote_check else db_ok,
            "sqlite_file_size_bytes": db_size_bytes,
            "sqlite_read_latency_ms": None if remote_check else db_read_ms,
            "startup_ms": self.startup_ms,
        }
