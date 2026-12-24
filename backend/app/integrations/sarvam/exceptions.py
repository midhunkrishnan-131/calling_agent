"""Classified exception hierarchy for the Sarvam AI adapter."""


class SarvamError(Exception):
    """Base exception for all Sarvam integration errors."""


class SarvamAuthError(SarvamError):
    """Raised when Sarvam authentication credentials are missing or invalid."""


class SarvamClientError(SarvamError):
    """Raised when a Sarvam API request fails, times out, or returns malformed data."""


class SarvamTimeoutError(SarvamClientError):
    """Raised when a Sarvam API request times out after retries."""


class SarvamInvalidResponseError(SarvamClientError):
    """Raised when a Sarvam API response is malformed or fails schema validation."""


class WebhookValidationError(SarvamError):
    """Raised when an incoming Sarvam webhook fails signature or payload validation."""
