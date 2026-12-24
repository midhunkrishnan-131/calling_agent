"""Persistent, redacted error log shown on the dashboard "Error Logs" page.

Entries come from three sources:
  * "server"  - WARNING/ERROR records written anywhere in the backend
  * "request" - every HTTP request answered with status >= 400
  * "browser" - JavaScript and network errors reported by the dashboard

Entries are kept in a local JSON-lines file (no database tables) and are capped.
Request bodies, query strings and cookies are never stored.
"""

import json
import logging
import threading
import traceback
import uuid
from collections import deque
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

from app.core.config import get_settings
from app.core.logging import redact_sensitive_text, request_id_var

MAX_ENTRIES = 1000
MAX_MESSAGE_CHARS = 1000
MAX_DETAIL_CHARS = 6000

# Failures from these loggers are already recorded once per request by the
# HTTP middleware, so the log handler ignores them to avoid duplicates.
_REQUEST_LOGGERS = {"diya.http", "diya.exceptions"}


def _clean(value: Optional[str], limit: int) -> str:
    return redact_sensitive_text(str(value or ""))[:limit]


class ErrorLogStore:
    """Thread-safe bounded error log backed by a JSON-lines file."""

    def __init__(self, path: Path, max_entries: int = MAX_ENTRIES) -> None:
        self.path = path
        self.max_entries = max_entries
        self._lock = threading.Lock()
        self._entries: Deque[Dict[str, Any]] = deque(maxlen=max_entries)
        self._lines_on_disk = 0
        self._load()

    def _load(self) -> None:
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                for line in handle:
                    self._lines_on_disk += 1
                    try:
                        self._entries.append(json.loads(line))
                    except ValueError:
                        continue
        except OSError:
            return

    def add(
        self,
        *,
        source: str,
        level: str,
        message: str,
        code: str = "",
        method: str = "",
        path: str = "",
        status: Optional[int] = None,
        detail: str = "",
        user: str = "",
    ) -> Dict[str, Any]:
        entry = {
            "id": uuid.uuid4().hex,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": source,
            "level": level,
            "code": _clean(code, 100),
            "message": _clean(message, MAX_MESSAGE_CHARS),
            "method": _clean(method, 10),
            "path": _clean(path, 300),
            "status": status,
            "detail": _clean(detail, MAX_DETAIL_CHARS),
            "user": _clean(user, 80),
            "request_id": _clean(request_id_var.get(), 64),
        }
        with self._lock:
            self._entries.append(entry)
            self._persist(entry)
        return entry

    def _persist(self, entry: Dict[str, Any]) -> None:
        # A logging failure must never break the request being logged; the
        # entry stays available in memory if the disk write fails.
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self._lines_on_disk >= self.max_entries * 2:
                self._rewrite()
                return
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
            self._lines_on_disk += 1
        except OSError:
            pass

    def _rewrite(self) -> None:
        with self.path.open("w", encoding="utf-8") as handle:
            for item in self._entries:
                handle.write(json.dumps(item, ensure_ascii=False) + "\n")
        self._lines_on_disk = len(self._entries)

    def list(
        self,
        limit: int = 200,
        level: str = "",
        source: str = "",
        search: str = "",
    ) -> List[Dict[str, Any]]:
        """Return matching entries, newest first."""
        needle = search.strip().lower()
        with self._lock:
            items = list(self._entries)
        result: List[Dict[str, Any]] = []
        for item in reversed(items):
            if level and item.get("level") != level:
                continue
            if source and item.get("source") != source:
                continue
            if needle and needle not in " ".join(
                str(item.get(key, "")) for key in ("code", "message", "path", "detail", "request_id")
            ).lower():
                continue
            result.append(item)
            if len(result) >= limit:
                break
        return result

    def clear(self) -> int:
        with self._lock:
            removed = len(self._entries)
            self._entries.clear()
            try:
                if self.path.exists():
                    self._rewrite()
            except OSError:
                pass
        return removed


@lru_cache
def get_error_log_store() -> ErrorLogStore:
    settings = get_settings()
    return ErrorLogStore(Path(settings.sqlite_db_path).parent / "logs" / "errors.jsonl")


class ErrorLogHandler(logging.Handler):
    """Copy backend WARNING and ERROR log records into the error log."""

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)

    def emit(self, record: logging.LogRecord) -> None:
        if record.name in _REQUEST_LOGGERS:
            return
        try:
            detail = ""
            if record.exc_info:
                detail = "".join(traceback.format_exception(*record.exc_info))
            get_error_log_store().add(
                source="server",
                level="warning" if record.levelno < logging.ERROR else "error",
                code=getattr(record, "error_code", "") or record.name,
                message=record.getMessage(),
                path=getattr(record, "path", ""),
                detail=detail,
            )
        except Exception:
            self.handleError(record)


def attach_error_log_handler() -> None:
    """Attach the handler to the root and uvicorn loggers."""
    handler = ErrorLogHandler()
    for name in ("", "uvicorn", "uvicorn.error"):
        logging.getLogger(name).addHandler(handler)


def record_failed_request(method: str, path: str, status: int, body: bytes) -> None:
    """Record a >= 400 response using the standard error payload when present."""
    # The dashboard asks "am I signed in?" on every load; a signed-out answer
    # is expected, as is the browser's automatic favicon request.
    if (status == 401 and path == "/api/v1/auth/me") or path == "/favicon.ico":
        return
    code, message, detail = f"HTTP_{status}", f"Request failed with status {status}", ""
    try:
        error = json.loads(body)["error"]
        code = error.get("code", code)
        message = error.get("message", message)
        if error.get("details"):
            detail = json.dumps(error["details"], indent=2, ensure_ascii=False)
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    get_error_log_store().add(
        source="request",
        level="error" if status >= 500 else "warning",
        code=code,
        message=message,
        method=method,
        path=path,
        status=status,
        detail=detail,
    )
