"""Secure Sarvam API authentication provider (never logs or exposes secrets)."""

from app.integrations.sarvam.exceptions import SarvamAuthError


class SarvamAuthProvider:
    """Builds authenticated headers for Sarvam API requests from environment config."""

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key.strip()

    def is_configured(self) -> bool:
        """Return True if an API key is present without exposing its value."""
        return bool(self._api_key)

    def get_headers(self) -> dict[str, str]:
        """Return HTTP headers required for Sarvam API calls."""
        if not self._api_key:
            raise SarvamAuthError("Sarvam API key is not configured.")
        return {
            "api-subscription-key": self._api_key,
            "Content-Type": "application/json",
        }

    def __repr__(self) -> str:
        return f"SarvamAuthProvider(configured={self.is_configured()})"
