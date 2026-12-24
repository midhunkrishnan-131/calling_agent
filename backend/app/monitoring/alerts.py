"""Configurable local alert rule evaluation for API, AI, RAG, Voice, and System metrics."""

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class AlertThresholds:
    """Thresholds for local monitoring alerts."""

    max_api_error_rate: float = 0.10
    min_requests_for_error_rate: int = 10
    max_p95_latency_ms: float = 1000.0
    max_ai_failures: int = 3
    max_process_memory_mb: float = 1024.0
    max_rag_fallback_rate: float = 0.60
    min_rag_queries_for_alert: int = 5
    max_voice_failures: int = 3


class AlertEvaluator:
    """Evaluates local metrics snapshots against AlertThresholds."""

    def __init__(self, thresholds: AlertThresholds | None = None) -> None:
        self.thresholds = thresholds or AlertThresholds()

    def evaluate(
        self,
        api_metrics: Dict[str, Any],
        llm_metrics: Dict[str, Any],
        rag_metrics: Dict[str, Any],
        voice_metrics: Dict[str, Any],
        system_metrics: Dict[str, Any],
    ) -> List[Dict[str, str]]:
        alerts: List[Dict[str, str]] = []
        t = self.thresholds

        if (
            api_metrics.get("total_requests", 0) >= t.min_requests_for_error_rate
            and api_metrics.get("error_rate", 0.0) > t.max_api_error_rate
        ):
            alerts.append({
                "rule": "high_api_error_rate",
                "severity": "warning",
                "message": f"API error rate {api_metrics['error_rate']:.1%} exceeds {t.max_api_error_rate:.0%}.",
            })

        if api_metrics.get("p95_latency_ms", 0.0) > t.max_p95_latency_ms:
            alerts.append({
                "rule": "high_p95_latency",
                "severity": "warning",
                "message": f"API p95 latency {api_metrics['p95_latency_ms']} ms exceeds {t.max_p95_latency_ms} ms.",
            })

        if llm_metrics.get("error_count", 0) >= t.max_ai_failures:
            alerts.append({
                "rule": "repeated_ai_provider_failures",
                "severity": "critical",
                "message": f"AI provider recorded {llm_metrics['error_count']} failures.",
            })

        if system_metrics.get("database_backend") == "supabase":
            if not system_metrics.get("database_ok", True):
                alerts.append({
                    "rule": "supabase_unavailable",
                    "severity": "critical",
                    "message": "Supabase database check failed.",
                })
        elif not system_metrics.get("sqlite_ok", True):
            alerts.append({
                "rule": "sqlite_unavailable",
                "severity": "critical",
                "message": "Local SQLite database check failed.",
            })

        proc_mem = system_metrics.get("process_memory_mb")
        if proc_mem is not None and proc_mem > t.max_process_memory_mb:
            alerts.append({
                "rule": "high_memory_usage",
                "severity": "warning",
                "message": f"Process memory {proc_mem} MB exceeds {t.max_process_memory_mb} MB.",
            })

        if (
            rag_metrics.get("query_count", 0) >= t.min_rag_queries_for_alert
            and rag_metrics.get("insufficient_evidence_rate", 0.0) > t.max_rag_fallback_rate
        ):
            alerts.append({
                "rule": "excessive_rag_fallback",
                "severity": "warning",
                "message": f"RAG insufficient-evidence rate {rag_metrics['insufficient_evidence_rate']:.1%} exceeds {t.max_rag_fallback_rate:.0%}.",
            })

        if voice_metrics.get("sessions_failed", 0) >= t.max_voice_failures:
            alerts.append({
                "rule": "repeated_voice_failures",
                "severity": "warning",
                "message": f"Voice simulation recorded {voice_metrics['sessions_failed']} failed sessions.",
            })

        return alerts
