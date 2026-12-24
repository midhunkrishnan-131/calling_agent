"""Verified Sarvam AI Chat Completions provider (`POST /v2/chat/completions`)."""

import json
import time
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx

from app.ai.provider_interface import (
    AIProvider,
    AIProviderAuthError,
    AIProviderError,
    AIProviderRateLimitError,
    AIProviderTimeoutError,
    ProviderMessage,
    ProviderResponse,
)
from app.core.logging import get_logger
from app.integrations.sarvam.authentication import SarvamAuthProvider
from app.integrations.sarvam.exceptions import SarvamAuthError

logger = get_logger("diya.ai.sarvam_chat")


class SarvamChatProvider(AIProvider):
    """Real LLM adapter for Sarvam's OpenAI-compatible Chat Completions API."""

    provider_name: str = "sarvam_chat"

    def __init__(
        self,
        api_key: str,
        model_name: str = "sarvam-105b-conversations",
        base_url: str = "https://api.sarvam.ai",
        chat_path: str = "/v2/chat/completions",
        temperature: float = 0.3,
        max_tokens: int = 256,
        timeout_seconds: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._auth = SarvamAuthProvider(api_key)
        self.model_name = model_name
        self.base_url = base_url.rstrip("/")
        self.chat_path = chat_path
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def _build_payload(
        self,
        system_instructions: str,
        messages: List[ProviderMessage],
        stream: bool = False,
    ) -> Dict[str, Any]:
        api_messages = [{"role": "system", "content": system_instructions}]
        for m in messages:
            api_messages.append({"role": m.role, "content": m.content})
        return {
            "model": self.model_name,
            "messages": api_messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": stream,
        }

    def _get_headers(self) -> Dict[str, str]:
        try:
            return self._auth.get_headers()
        except SarvamAuthError as exc:
            raise AIProviderAuthError(
                "Sarvam API key is missing or not configured.",
                provider=self.provider_name,
            ) from exc

    def _raise_for_http_status(self, status_code: int) -> None:
        if status_code in (401, 403):
            raise AIProviderAuthError(
                f"Sarvam Chat authentication failed (HTTP {status_code}).",
                provider=self.provider_name,
            )
        if status_code == 429:
            raise AIProviderRateLimitError(
                "Sarvam Chat API rate limit exceeded.",
                provider=self.provider_name,
            )
        if status_code >= 400:
            raise AIProviderError(
                f"Sarvam Chat API returned HTTP {status_code}.",
                provider=self.provider_name,
            )

    async def generate_response(
        self,
        system_instructions: str,
        messages: List[ProviderMessage],
    ) -> ProviderResponse:
        headers = self._get_headers()
        url = f"{self.base_url}{self.chat_path}"
        payload = self._build_payload(system_instructions, messages, stream=False)

        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self._transport,
            ) as client:
                resp = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise AIProviderTimeoutError(
                "Sarvam Chat API request timed out.",
                provider=self.provider_name,
            ) from exc
        except httpx.TransportError as exc:
            raise AIProviderError(
                "Sarvam Chat API is unavailable.",
                provider=self.provider_name,
            ) from exc

        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        self._raise_for_http_status(resp.status_code)

        try:
            data = resp.json()
            choices = data["choices"]
            content = str(choices[0]["message"]["content"]).strip()
        except Exception as exc:
            raise AIProviderError(
                "Sarvam Chat API returned an invalid response payload.",
                provider=self.provider_name,
            ) from exc

        if not content:
            raise AIProviderError(
                "Sarvam Chat API returned empty message content.",
                provider=self.provider_name,
            )

        raw_usage = data.get("usage")
        usage: Optional[Dict[str, int]] = None
        if isinstance(raw_usage, dict):
            usage = {
                "prompt_tokens": int(raw_usage.get("prompt_tokens", 0)),
                "completion_tokens": int(raw_usage.get("completion_tokens", 0)),
                "total_tokens": int(raw_usage.get("total_tokens", 0)),
            }

        logger.info(
            f"SarvamChatProvider completed (model={self.model_name}, latency_ms={latency_ms})"
        )
        return ProviderResponse(
            content=content,
            provider=self.provider_name,
            model=self.model_name,
            latency_ms=latency_ms,
            usage=usage,
        )

    async def generate_stream(
        self,
        system_instructions: str,
        messages: List[ProviderMessage],
    ) -> AsyncIterator[str]:
        headers = self._get_headers()
        url = f"{self.base_url}{self.chat_path}"
        payload = self._build_payload(system_instructions, messages, stream=True)

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self._transport,
            ) as client:
                async with client.stream("POST", url, headers=headers, json=payload) as resp:
                    self._raise_for_http_status(resp.status_code)
                    async for line in resp.aiter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        chunk_str = line[len("data:") :].strip()
                        if chunk_str == "[DONE]":
                            break
                        try:
                            obj = json.loads(chunk_str)
                            delta = obj["choices"][0].get("delta", {})
                            piece = delta.get("content")
                            if piece:
                                yield str(piece)
                        except Exception:
                            continue
        except httpx.TimeoutException as exc:
            raise AIProviderTimeoutError(
                "Sarvam Chat streaming request timed out.",
                provider=self.provider_name,
            ) from exc
        except httpx.TransportError as exc:
            raise AIProviderError(
                "Sarvam Chat streaming API is unavailable.",
                provider=self.provider_name,
            ) from exc
