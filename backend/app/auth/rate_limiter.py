"""Sliding-window brute-force protection for admin login attempts."""

import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple


class LoginRateLimiter:
    """Tracks failed login attempts per (username, client_ip) and enforces lockout."""

    def __init__(self, max_attempts: int = 5, lockout_seconds: int = 300) -> None:
        self._max_attempts = max(1, max_attempts)
        self._lockout_seconds = max(1, lockout_seconds)
        self._failures: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)

    def _prune(self, key: Tuple[str, str], now: float) -> None:
        dq = self._failures[key]
        cutoff = now - self._lockout_seconds
        while dq and dq[0] < cutoff:
            dq.popleft()
        if not dq:
            self._failures.pop(key, None)

    def is_locked(self, username: str, client_ip: str) -> bool:
        """Return True if the (username, client_ip) pair is currently locked out."""
        key = (username.lower().strip(), client_ip.strip())
        now = time.monotonic()
        if key not in self._failures:
            return False
        self._prune(key, now)
        return len(self._failures.get(key, ())) >= self._max_attempts

    def record_failure(self, username: str, client_ip: str) -> int:
        """Record a failed login attempt and return current failure count in window."""
        key = (username.lower().strip(), client_ip.strip())
        now = time.monotonic()
        self._prune(key, now)
        self._failures[key].append(now)
        return len(self._failures[key])

    def reset(self, username: str, client_ip: str) -> None:
        """Clear recorded failures after a successful login."""
        key = (username.lower().strip(), client_ip.strip())
        self._failures.pop(key, None)
