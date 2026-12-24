"""Sarvam webhook signature verification and duplicate event handler."""

import hashlib
import hmac
from collections import OrderedDict
from typing import Optional

from app.integrations.sarvam.exceptions import WebhookValidationError


def verify_sarvam_signature(
    raw_body: bytes,
    signature_header: Optional[str],
    webhook_secret: str,
) -> None:
    """Verify HMAC-SHA256 webhook signature when a webhook secret is configured."""
    secret = webhook_secret.strip()
    if not secret:
        return
    if not signature_header or not signature_header.strip():
        raise WebhookValidationError("Missing Sarvam webhook signature header.")

    provided = signature_header.strip()
    if provided.startswith("sha256="):
        provided = provided[len("sha256=") :]

    expected = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(provided.lower(), expected.lower()):
        raise WebhookValidationError("Invalid Sarvam webhook signature.")


class EventDeduplicator:
    """Bounded in-memory idempotency guard for duplicate Sarvam webhook deliveries."""

    def __init__(self, max_entries: int = 1000) -> None:
        self._max_entries = max_entries
        self._seen: OrderedDict[str, bool] = OrderedDict()

    def is_duplicate(self, event_key: str) -> bool:
        """Return True if event_key was already processed; otherwise record it."""
        if event_key in self._seen:
            return True
        self._seen[event_key] = True
        if len(self._seen) > self._max_entries:
            self._seen.popitem(last=False)
        return False


class SarvamWebhookHandler:
    """Validates incoming Sarvam webhook requests and guards against duplicates."""

    def __init__(
        self,
        webhook_secret: str = "",
        deduplicator: EventDeduplicator | None = None,
    ) -> None:
        self._webhook_secret = webhook_secret
        self.deduplicator = deduplicator or EventDeduplicator()

    def verify(self, raw_body: bytes, signature_header: Optional[str]) -> None:
        verify_sarvam_signature(raw_body, signature_header, self._webhook_secret)
