# Stage 7H: Observability Architecture

## 1. Overview
Diya AI 2.0 Stage 7H adds lightweight, zero-external-infra local observability across logging, HTTP metrics, LLM telemetry, RAG stage timings, simulated voice telemetry, system resources, readiness diagnostics, alert rules, and the Admin Dashboard Monitoring tab (`#page-monitoring`).

## 2. Components
- **Structured Logging (`backend/app/core/logging.py`):** JSON logs with UTC timestamp, `level`, `logger`, `module`, `request_id`, `trace_id`, `operation`, `duration_ms`, and regex secret redaction (`redact_sensitive_text`).
- **Monitoring Package (`backend/app/monitoring/`):**
  - `api_metrics.py` (`APIMetricsCollector`)
  - `rag_metrics.py` (`RAGMetricsTracker`)
  - `voice_metrics.py` (`VoiceMetricsTracker`)
  - `system_metrics.py` (`SystemResourceMonitor`)
  - `alerts.py` (`AlertEvaluator`, `AlertThresholds`)
- **LLM Observability (`backend/app/ai/llm_observability.py`):** Extended `LLMObservabilityTracker` separating `mock_provider_metrics` and `real_provider_metrics`.
- **Protected Endpoints (`backend/app/api/routes/monitoring.py`):** `GET /api/v1/monitoring/summary`, `/metrics`, `/alerts` (RBAC-protected; `recent_errors` restricted to `owner`/`admin`).
