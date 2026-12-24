# Stage 7H: API Metrics Report

## 1. Bounded Metric Collection (`APIMetricsCollector`)
- Tracks `total_requests`, `successful_requests`, `failed_requests`, `error_rate`, `requests_per_minute` (60s sliding window), `status_distribution`, `avg_latency_ms`, `p50_latency_ms`, `p95_latency_ms`, `p99_latency_ms`, and per-endpoint stats.
- Uses FastAPI's `request.scope.get("route").path` template (e.g., `/api/v1/voice/simulations/{session_id}`) so dynamic IDs, user IDs, and query strings are **never** used as metric labels.
- Verified in `test_7h_api_metrics_and_latency_percentiles`.
