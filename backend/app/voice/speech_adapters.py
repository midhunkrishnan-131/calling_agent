"""Speech input and speech output adapter interfaces with deterministic mock implementations."""

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

SpeechInputMode = Literal[
    "normal",
    "empty",
    "unclear",
    "delayed",
    "repeated",
    "recognition_error",
]


class SpeechRecognitionError(Exception):
    """Raised when simulated speech recognition fails."""


class SpeechPlaybackError(Exception):
    """Raised when simulated speech output playback fails."""


@dataclass(frozen=True)
class SpeechInputResult:
    """Normalized utterance produced by a SpeechInputAdapter."""

    text: str
    language: str
    confidence: float
    is_empty: bool = False
    is_unclear: bool = False
    delayed_ms: float = 0.0
    is_repeated: bool = False


@dataclass(frozen=True)
class SpeechOutputResult:
    """Simulated speech playback status produced by a SpeechOutputAdapter."""

    text: str
    status: Literal["completed", "interrupted", "failed"]
    audio_status: str
    simulated_duration_ms: float
    interrupted: bool = False


class SpeechInputAdapter(ABC):
    """Boundary interface for speech-to-text input (future Sarvam STT compatible)."""

    @abstractmethod
    async def capture_utterance(
        self,
        raw_text: str,
        language: str = "en",
        mode: SpeechInputMode = "normal",
        delay_seconds: float = 0.0,
    ) -> SpeechInputResult:
        """Capture and normalize user speech input."""


class SpeechOutputAdapter(ABC):
    """Boundary interface for text-to-speech output (future Sarvam TTS compatible)."""

    @abstractmethod
    async def speak(
        self,
        text: str,
        language: str = "en",
        duration_seconds: float = 0.0,
        simulate_failure: bool = False,
    ) -> SpeechOutputResult:
        """Simulate speech synthesis and playback."""


class MockSpeechInputAdapter(SpeechInputAdapter):
    """Deterministic mock speech input adapter for Stage 7F local simulation."""

    def __init__(self) -> None:
        self._last_utterances: dict[str, str] = {}

    async def capture_utterance(
        self,
        raw_text: str,
        language: str = "en",
        mode: SpeechInputMode = "normal",
        delay_seconds: float = 0.0,
    ) -> SpeechInputResult:
        if mode == "recognition_error":
            raise SpeechRecognitionError("Simulated speech recognition failure.")
        if mode == "delayed" and delay_seconds > 0:
            await asyncio.sleep(delay_seconds)
        cleaned = (raw_text or "").strip()
        if mode == "empty" or not cleaned:
            return SpeechInputResult(
                text="",
                language=language,
                confidence=0.0,
                is_empty=True,
                delayed_ms=round(delay_seconds * 1000, 2),
            )
        if mode == "unclear":
            return SpeechInputResult(
                text=cleaned,
                language=language,
                confidence=0.25,
                is_unclear=True,
                delayed_ms=round(delay_seconds * 1000, 2),
            )
        is_repeated = mode == "repeated" or (
            self._last_utterances.get(language) == cleaned
        )
        self._last_utterances[language] = cleaned
        return SpeechInputResult(
            text=cleaned,
            language=language,
            confidence=0.96,
            is_repeated=is_repeated,
            delayed_ms=round(delay_seconds * 1000, 2),
        )


class MockSpeechOutputAdapter(SpeechOutputAdapter):
    """Deterministic mock speech output adapter (no fake audio files generated)."""

    async def speak(
        self,
        text: str,
        language: str = "en",
        duration_seconds: float = 0.0,
        simulate_failure: bool = False,
    ) -> SpeechOutputResult:
        if simulate_failure:
            raise SpeechPlaybackError("Simulated speech playback failure.")
        try:
            if duration_seconds > 0:
                await asyncio.sleep(duration_seconds)
        except asyncio.CancelledError:
            return SpeechOutputResult(
                text=text,
                status="interrupted",
                audio_status="simulated_playback_interrupted",
                simulated_duration_ms=round(duration_seconds * 1000, 2),
                interrupted=True,
            )
        return SpeechOutputResult(
            text=text,
            status="completed",
            audio_status="simulated_tts_ready",
            simulated_duration_ms=round(duration_seconds * 1000, 2),
            interrupted=False,
        )
