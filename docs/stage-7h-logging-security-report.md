# Stage 7H: Logging & Security Report

## 1. Request Correlation & Log Format
- `log_requests` middleware in `backend/app/main.py` reads or generates `X-Request-ID` (`req-...`) and `X-Trace-ID` (`trc-...`), binds them via `contextvars` (`set_request_context` / `reset_request_context`), and returns them in response headers.
- Verified in `test_7h_alert_thresholds_and_monitoring_rbac` (`X-Request-ID` echoed) and `test_7h_structured_logging_request_id_and_redaction`.

## 2. Secret Redaction & Privacy
- `redact_sensitive_text()` masks `Bearer ...`, `api_key=...`, `password=...`, `secret=...`, `token=...`, `sk-...`, and `diya_session=...` cookies with `[REDACTED]`.
- `get_recent_safe_errors()` stores only redacted summaries (max 50), and `GET /api/v1/monitoring/summary` returns `recent_errors: []` for `viewer` role (`test_7h_alert_thresholds_and_monitoring_rbac`).
