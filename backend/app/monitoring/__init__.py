"""Centralized Stage 7H observability registry."""

from functools import lru_cache

from app.monitoring.alerts import AlertEvaluator, AlertThresholds
from app.monitoring.api_metrics import APIMetricsCollector
from app.monitoring.rag_metrics import RAGMetricsTracker
from app.monitoring.system_metrics import SystemResourceMonitor
from app.monitoring.voice_metrics import VoiceMetricsTracker


@lru_cache
def get_api_metrics() -> APIMetricsCollector:
    return APIMetricsCollector()


@lru_cache
def get_rag_metrics() -> RAGMetricsTracker:
    return RAGMetricsTracker()


@lru_cache
def get_voice_metrics() -> VoiceMetricsTracker:
    return VoiceMetricsTracker()


@lru_cache
def get_system_monitor() -> SystemResourceMonitor:
    return SystemResourceMonitor()


@lru_cache
def get_alert_evaluator() -> AlertEvaluator:
    return AlertEvaluator()


__all__ = [
    "APIMetricsCollector",
    "AlertEvaluator",
    "AlertThresholds",
    "RAGMetricsTracker",
    "SystemResourceMonitor",
    "VoiceMetricsTracker",
    "get_alert_evaluator",
    "get_api_metrics",
    "get_rag_metrics",
    "get_system_monitor",
    "get_voice_metrics",
]
