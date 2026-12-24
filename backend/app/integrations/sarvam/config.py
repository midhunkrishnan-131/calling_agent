"""Sarvam AI adapter configuration."""

from dataclasses import dataclass

from app.core.config import Settings
from app.integrations.sarvam.authentication import SarvamAuthProvider
from app.integrations.sarvam.exceptions import SarvamAuthError


@dataclass(frozen=True)
class SarvamConfig:
    """Configuration for Sarvam AI adapter (never exposes secrets in repr/logs)."""

    api_key: str
    webhook_secret: str
    base_url: str = "https://api.sarvam.ai"
    timeout_seconds: float = 10.0
    max_retries: int = 2
    backoff_base_seconds: float = 0.05

    def __repr__(self) -> str:
        return (
            f"SarvamConfig(base_url={self.base_url!r}, "
            f"timeout_seconds={self.timeout_seconds}, "
            f"max_retries={self.max_retries}, "
            f"api_key_configured={bool(self.api_key)}, "
            f"webhook_secret_configured={bool(self.webhook_secret)})"
        )

    @classmethod
    def from_settings(cls, settings: Settings) -> "SarvamConfig":
        return cls(
            api_key=settings.sarvam_api_key,
            webhook_secret=settings.sarvam_webhook_secret,
            base_url=settings.sarvam_base_url.rstrip("/"),
            timeout_seconds=settings.sarvam_timeout_seconds,
            max_retries=settings.sarvam_max_retries,
        )


__all__ = ["SarvamAuthError", "SarvamAuthProvider", "SarvamConfig"]
