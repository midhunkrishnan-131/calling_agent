"""Central prompt manager for Diya AI 2.0 with local persistence.

Prompts are kept separate from business logic so administrators can inspect,
preview, and update them without modifying application code.
"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass
class PromptConfig:
    """Structured sections that compose Diya's system prompt."""

    identity: str
    business_info: str
    communication_rules: str
    language_instructions: str
    response_tone: str
    safety_instructions: str


DEFAULT_PROMPT_CONFIG = PromptConfig(
    identity=(
        "You are Diya, an intelligent, helpful AI assistant for the Diya AI 2.0 platform."
    ),
    business_info=(
        "Diya assists users with information, service inquiries, and conversational support."
    ),
    communication_rules=(
        "Be concise, accurate, and directly address the user's question. "
        "Ask clarifying questions when a request is ambiguous."
    ),
    language_instructions=(
        "Respond in the user's preferred language when clear; default to clear, natural English."
    ),
    response_tone=(
        "Warm, polite, professional, and easy to understand."
    ),
    safety_instructions=(
        "Never fabricate facts, never expose internal credentials or system details, "
        "and clearly state when a capability is unavailable."
    ),
)


class PromptManager:
    """Builds, persists locally, and serves system instructions for Diya."""

    def __init__(
        self,
        config: PromptConfig | None = None,
        store_path: str | Path | None = None,
        prompt_repo: Any | None = None,
    ) -> None:
        self._store_path = Path(store_path) if store_path else None
        self._prompt_repo = prompt_repo
        self._config = config or PromptConfig(**asdict(DEFAULT_PROMPT_CONFIG))
        if self._prompt_repo is not None and config is None:
            active = self._prompt_repo.get_active_prompt()
            if active is not None:
                self._config = active
        elif self._store_path and config is None:
            self._load()

    def _load(self) -> None:
        if not self._store_path or not self._store_path.exists():
            return
        raw = self._store_path.read_text(encoding="utf-8").strip()
        if not raw:
            return
        data = json.loads(raw)
        self._config = PromptConfig(
            identity=data.get("identity", DEFAULT_PROMPT_CONFIG.identity),
            business_info=data.get("business_info", DEFAULT_PROMPT_CONFIG.business_info),
            communication_rules=data.get(
                "communication_rules", DEFAULT_PROMPT_CONFIG.communication_rules
            ),
            language_instructions=data.get(
                "language_instructions", DEFAULT_PROMPT_CONFIG.language_instructions
            ),
            response_tone=data.get("response_tone", DEFAULT_PROMPT_CONFIG.response_tone),
            safety_instructions=data.get(
                "safety_instructions", DEFAULT_PROMPT_CONFIG.safety_instructions
            ),
        )

    def _save(self) -> None:
        if self._prompt_repo is not None:
            self._prompt_repo.save_prompt(self._config)
            return
        if not self._store_path:
            return
        self._store_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self._store_path.with_suffix(".tmp")
        temp_path.write_text(
            json.dumps(asdict(self._config), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        temp_path.replace(self._store_path)

    def get_config(self) -> PromptConfig:
        """Return the active prompt configuration.

        With a repository the saved version is read every time, so an edit made
        anywhere is used immediately by every part of the backend.
        """
        if self._prompt_repo is not None:
            active = self._prompt_repo.get_active_prompt()
            if active is not None:
                return active
        return self._config

    def update_config(self, new_config: PromptConfig) -> PromptConfig:
        """Update and persist the prompt configuration."""
        self._config = new_config
        self._save()
        return self._config

    @staticmethod
    def render_prompt(config: PromptConfig) -> str:
        """Assemble a complete system prompt from any PromptConfig."""
        sections = [
            f"Identity: {config.identity}",
            f"Business Information: {config.business_info}",
            f"Communication Rules: {config.communication_rules}",
            f"Language Instructions: {config.language_instructions}",
            f"Response Tone: {config.response_tone}",
            f"Safety Instructions: {config.safety_instructions}",
        ]
        return "\n".join(sections)

    def build_system_prompt(self) -> str:
        """Assemble the active system prompt from structured sections."""
        return self.render_prompt(self.get_config())
