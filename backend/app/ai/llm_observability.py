"""Privacy-safe observability metrics for LLM inference and RAG fallbacks."""

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 2)


@dataclass
class ProviderBucket:
    """Separated counters for mock vs real LLM provider calls."""

    request_count: int = 0
    success_count: int = 0
    failure_count: int = 0
    timeout_count: int = 0
    rate_limit_count: int = 0
    auth_error_count: int = 0
    fallback_count: int = 0
    total_latency_ms: float = 0.0
    latencies_ms: Deque[float] = field(default_factory=lambda: deque(maxlen=500))
    ttft_ms_samples: Deque[float] = field(default_factory=lambda: deque(maxlen=500))

    def to_dict(self) -> Dict[str, Any]:
        avg_lat = round(self.total_latency_ms / self.success_count, 2) if self.success_count else 0.0
        avg_ttft = round(sum(self.ttft_ms_samples) / len(self.ttft_ms_samples), 2) if self.ttft_ms_samples else 0.0
        return {
            "request_count": self.request_count,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "timeout_count": self.timeout_count,
            "rate_limit_count": self.rate_limit_count,
            "auth_error_count": self.auth_error_count,
            "fallback_count": self.fallback_count,
            "avg_latency_ms": avg_lat,
            "p95_latency_ms": _percentile(list(self.latencies_ms), 95),
            "avg_ttft_ms": avg_ttft,
        }


@dataclass
class LLMObservabilityTracker:
    """Tracks aggregate LLM latency, token usage, errors, and fallback counts.

    Never stores or logs API keys, PII, or full conversation contents.
    """

    request_count: int = 0
    success_count: int = 0
    error_count: int = 0
    timeout_count: int = 0
    rate_limit_count: int = 0
    auth_error_count: int = 0
    fallback_count: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    total_latency_ms: float = 0.0
    last_provider: str = "mock"
    last_model: str = "mock"
    latencies_ms: Deque[float] = field(default_factory=lambda: deque(maxlen=500))
    ttft_ms_samples: Deque[float] = field(default_factory=lambda: deque(maxlen=500))
    mock_bucket: ProviderBucket = field(default_factory=ProviderBucket)
    real_bucket: ProviderBucket = field(default_factory=ProviderBucket)

    def _bucket_for(self, provider: str) -> ProviderBucket:
        return self.mock_bucket if provider == "mock" else self.real_bucket

    def record_success(
        self,
        provider: str,
        model: str,
        latency_ms: float,
        usage: Dict[str, int] | None = None,
        used_fallback: bool = False,
        ttft_ms: float | None = None,
    ) -> None:
        self.request_count += 1
        self.success_count += 1
        self.last_provider = provider
        self.last_model = model or provider
        lat = max(0.0, latency_ms)
        self.total_latency_ms += lat
        self.latencies_ms.append(lat)
        if ttft_ms is not None and ttft_ms >= 0:
            self.ttft_ms_samples.append(ttft_ms)
        if used_fallback:
            self.fallback_count += 1
        if usage:
            self.total_prompt_tokens += int(usage.get("prompt_tokens", 0))
            self.total_completion_tokens += int(usage.get("completion_tokens", 0))
            self.total_tokens += int(usage.get("total_tokens", 0))

        bucket = self._bucket_for(provider)
        bucket.request_count += 1
        bucket.success_count += 1
        bucket.total_latency_ms += lat
        bucket.latencies_ms.append(lat)
        if ttft_ms is not None and ttft_ms >= 0:
            bucket.ttft_ms_samples.append(ttft_ms)
        if used_fallback:
            bucket.fallback_count += 1

    def record_error(
        self,
        is_timeout: bool = False,
        is_rate_limit: bool = False,
        is_auth_error: bool = False,
        provider: str | None = None,
    ) -> None:
        self.request_count += 1
        self.error_count += 1
        if is_timeout:
            self.timeout_count += 1
        if is_rate_limit:
            self.rate_limit_count += 1
        if is_auth_error:
            self.auth_error_count += 1

        bucket = self._bucket_for(provider or self.last_provider)
        bucket.request_count += 1
        bucket.failure_count += 1
        if is_timeout:
            bucket.timeout_count += 1
        if is_rate_limit:
            bucket.rate_limit_count += 1
        if is_auth_error:
            bucket.auth_error_count += 1

    def snapshot(self) -> Dict[str, Any]:
        avg_latency = (
            round(self.total_latency_ms / self.success_count, 2)
            if self.success_count > 0
            else 0.0
        )
        avg_ttft = (
            round(sum(self.ttft_ms_samples) / len(self.ttft_ms_samples), 2)
            if self.ttft_ms_samples
            else 0.0
        )
        return {
            "provider": self.last_provider,
            "model": self.last_model,
            "is_mock": self.last_provider == "mock",
            "request_count": self.request_count,
            "success_count": self.success_count,
            "error_count": self.error_count,
            "timeout_count": self.timeout_count,
            "rate_limit_count": self.rate_limit_count,
            "auth_error_count": self.auth_error_count,
            "fallback_count": self.fallback_count,
            "avg_latency_ms": avg_latency,
            "p95_latency_ms": _percentile(list(self.latencies_ms), 95),
            "avg_ttft_ms": avg_ttft,
            "token_usage": {
                "prompt_tokens": self.total_prompt_tokens,
                "completion_tokens": self.total_completion_tokens,
                "total_tokens": self.total_tokens,
            },
            "mock_provider_metrics": self.mock_bucket.to_dict(),
            "real_provider_metrics": self.real_bucket.to_dict(),
        }
