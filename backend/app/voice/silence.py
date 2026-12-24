"""Configurable silence and timeout policy manager for voice simulations."""

from dataclasses import dataclass
from typing import Literal

SilenceType = Literal["no_initial_response", "short_pause", "long_silence", "speech_timeout"]


@dataclass(frozen=True)
class SilencePolicy:
    """Configurable silence thresholds and retry prompts."""

    max_silence_attempts: int = 2
    max_waiting_seconds: float = 30.0
    retry_prompt_en: str = "I didn't hear anything. Could you please repeat that?"
    retry_prompt_ml: str = "ക്ഷമിക്കണം, ഒന്നും കേട്ടില്ല. ദയവായി വീണ്ടും പറയാമോ?"
    timeout_message_en: str = "No response was received. Ending the call now. Goodbye."


@dataclass(frozen=True)
class SilenceDecision:
    """Result of evaluating a silence event."""

    should_terminate: bool
    retry_message: str
    silence_count: int
    reason: str


class SilenceDetector:
    """Evaluates silence events against SilencePolicy."""

    def __init__(self, policy: SilencePolicy | None = None) -> None:
        self.policy = policy or SilencePolicy()

    def evaluate(
        self,
        current_silence_count: int,
        silence_type: SilenceType = "long_silence",
        language: str = "en",
        elapsed_waiting_seconds: float = 0.0,
    ) -> SilenceDecision:
        if silence_type == "short_pause":
            return SilenceDecision(
                should_terminate=False,
                retry_message="",
                silence_count=current_silence_count,
                reason="Short pause tolerated.",
            )

        new_count = current_silence_count + 1
        exceeded_wait = elapsed_waiting_seconds >= self.policy.max_waiting_seconds
        if silence_type == "speech_timeout" or exceeded_wait or new_count > self.policy.max_silence_attempts:
            return SilenceDecision(
                should_terminate=True,
                retry_message=self.policy.timeout_message_en,
                silence_count=new_count,
                reason=f"Silence limit reached ({silence_type}).",
            )

        retry_msg = (
            self.policy.retry_prompt_ml
            if language == "ml"
            else self.policy.retry_prompt_en
        )
        return SilenceDecision(
            should_terminate=False,
            retry_message=retry_msg,
            silence_count=new_count,
            reason=f"Prompting user after {silence_type} (attempt {new_count}).",
        )
