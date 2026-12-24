"""Bounded API metrics collector (request counts, status distribution, p50/p95/p99, RPM)."""

import threading
import time
from collections import defaultdict, deque
from typing import Any, Deque, Dict, List


def _pct(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 2)


class APIMetricsCollector:
    """Thread-safe bounded metrics collector for FastAPI endpoints."""

    def __init__(self, max_samples: int = 1000) -> None:
        self._lock = threading.Lock()
        self._total_requests = 0
        self._success_requests = 0
        self._failed_requests = 0
        self._status_distribution: Dict[str, int] = defaultdict(int)
        self._latencies: Deque[float] = deque(maxlen=max_samples)
        self._recent_timestamps: Deque[float] = deque(maxlen=5000)
        self._endpoint_stats: Dict[str, Dict[str, Any]] = {}

    def record(self, method: str, route_template: str, status_code: int, duration_ms: float) -> None:
        label = f"{method.upper()} {route_template}"
        now = time.time()
        lat = max(0.0, float(duration_ms))
        with self._lock:
            self._total_requests += 1
            if 200 <= status_code < 400:
                self._success_requests += 1
            else:
                self._failed_requests += 1

            self._status_distribution[str(status_code)] += 1
            self._latencies.append(lat)
            self._recent_timestamps.append(now)

            ep = self._endpoint_stats.setdefault(
                label,
                {
                    "count": 0,
                    "errors": 0,
                    "latencies": deque(maxlen=200),
                },
            )
            ep["count"] += 1
            if status_code >= 400:
                ep["errors"] += 1
            ep["latencies"].append(lat)

    def snapshot(self) -> Dict[str, Any]:
        cutoff = time.time() - 60.0
        with self._lock:
            while self._recent_timestamps and self._recent_timestamps[0] < cutoff:
                self._recent_timestamps.popleft()
            rpm = len(self._recent_timestamps)
            lats = list(self._latencies)
            avg_lat = round(sum(lats) / len(lats), 2) if lats else 0.0
            error_rate = (
                round(self._failed_requests / self._total_requests, 4)
                if self._total_requests > 0
                else 0.0
            )
            endpoints = {}
            for ep_name, data in sorted(self._endpoint_stats.items()):
                ep_lats = list(data["latencies"])
                endpoints[ep_name] = {
                    "count": data["count"],
                    "errors": data["errors"],
                    "avg_latency_ms": round(sum(ep_lats) / len(ep_lats), 2) if ep_lats else 0.0,
                    "p95_latency_ms": _pct(ep_lats, 95),
                }
            return {
                "total_requests": self._total_requests,
                "successful_requests": self._success_requests,
                "failed_requests": self._failed_requests,
                "error_rate": error_rate,
                "requests_per_minute": rpm,
                "status_distribution": dict(self._status_distribution),
                "avg_latency_ms": avg_lat,
                "p50_latency_ms": _pct(lats, 50),
                "p95_latency_ms": _pct(lats, 95),
                "p99_latency_ms": _pct(lats, 99),
                "endpoints": endpoints,
            }
