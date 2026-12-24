"""Structured JSON-style logging with request/trace correlation and secret redaction."""

import contextvars
import json
import logging
import re
import sys
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional, Tuple

request_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("request_id", default=None)
trace_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("trace_id", default=None)

_REDACTION_PATTERNS = (
    re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"((?:api[_-]?key|api[_-]?subscription[_-]?key|secret|password|token|authorization)\s*[:=]\s*)([^\s,;\"']+)", re.IGNORECASE),
    re.compile(r"\bsk-[A-Za-z0-9]{10,}\b"),
    re.compile(r"\bsb_(?:secret|publishable)_[A-Za-z0-9_\-]{8,}"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+"),
    re.compile(r"(diya_session=)[^;\s]+", re.IGNORECASE),
)

_RECENT_ERRORS: Deque[Dict[str, Any]] = deque(maxlen=50)


def redact_sensitive_text(text: str) -> str:
    """Mask secrets, tokens, passwords, and session cookies before logging."""
    redacted = text
    for pat in _REDACTION_PATTERNS:
        if pat.groups >= 2:
            redacted = pat.sub(r"\1[REDACTED]", redacted)
        elif pat.groups == 1:
            redacted = pat.sub(r"\1[REDACTED]", redacted)
        else:
            redacted = pat.sub("[REDACTED]", redacted)
    return redacted


def set_request_context(request_id: Optional[str], trace_id: Optional[str]) -> Tuple[contextvars.Token[Optional[str]], contextvars.Token[Optional[str]]]:
    """Bind request_id and trace_id to the current async/thread context."""
    return request_id_var.set(request_id), trace_id_var.set(trace_id)


def reset_request_context(tokens: Tuple[contextvars.Token[Optional[str]], contextvars.Token[Optional[str]]]) -> None:
    """Restore previous request_id and trace_id contextvars."""
    req_tok, trace_tok = tokens
    request_id_var.reset(req_tok)
    trace_id_var.reset(trace_tok)


def record_safe_error(
    error_category: str,
    error_code: str,
    message: str,
    path: str = "",
) -> None:
    """Store a privacy-safe error summary for local monitoring diagnostics."""
    _RECENT_ERRORS.appendleft(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": request_id_var.get() or "-",
            "trace_id": trace_id_var.get() or "-",
            "error_category": error_category,
            "error_code": error_code,
            "path": path,
            "message": redact_sensitive_text(message)[:200],
        }
    )


def get_recent_safe_errors(limit: int = 20) -> List[Dict[str, Any]]:
    """Return up to `limit` recent redacted error summaries."""
    return list(_RECENT_ERRORS)[:limit]


class StructuredFormatter(logging.Formatter):
    """Format log records as single-line JSON objects with correlation and redaction."""

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "module": record.module,
            "request_id": getattr(record, "request_id", None) or request_id_var.get(),
            "trace_id": getattr(record, "trace_id", None) or trace_id_var.get(),
            "message": redact_sensitive_text(record.getMessage()),
        }

        for key in (
            "operation",
            "method",
            "path",
            "status_code",
            "duration_ms",
            "session_id",
            "error_code",
            "error_category",
        ):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value

        if record.exc_info:
            payload["exception"] = redact_sensitive_text(self.formatException(record.exc_info))

        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    """Configure root and application loggers with structured formatting."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructuredFormatter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(numeric_level)

    for logger_name in ("uvicorn", "uvicorn.error"):
        uvicorn_logger = logging.getLogger(logger_name)
        uvicorn_logger.handlers.clear()
        uvicorn_logger.addHandler(handler)
        uvicorn_logger.setLevel(numeric_level)
        uvicorn_logger.propagate = False


def get_logger(name: str) -> logging.Logger:
    """Return a namespaced logger."""
    return logging.getLogger(name)
