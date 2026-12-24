# Stage 7H: Alert Rules

Configured in `backend/app/monitoring/alerts.py` (`AlertThresholds` + `AlertEvaluator`):

| Rule | Default Threshold | Severity |
| --- | --- | --- |
| `high_api_error_rate` | `error_rate > 10%` (with `>= 10` requests) | `warning` |
| `high_p95_latency` | `p95_latency_ms > 1000.0` | `warning` |
| `repeated_ai_provider_failures` | `error_count >= 3` | `critical` |
| `sqlite_unavailable` | `sqlite_ok == False` | `critical` |
| `high_memory_usage` | `process_memory_mb > 1024.0` | `warning` |
| `excessive_rag_fallback` | `insufficient_evidence_rate > 60%` (with `>= 5` queries) | `warning` |
| `repeated_voice_failures` | `sessions_failed >= 3` | `warning` |

All 7 rules are verified in `test_7h_alert_thresholds_and_monitoring_rbac`. Alerts are displayed in the Monitoring Dashboard and local API responses only (no external email/SMS).
