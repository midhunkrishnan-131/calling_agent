"""Environment-based application configuration."""

from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    app_name: str = "diya-backend"
    app_env: str = "development"
    debug: bool = True
    log_level: str = "INFO"
    ai_provider: str = "mock"
    llm_model: str = "sarvam-105b-conversations"
    llm_temperature: float = 0.3
    llm_max_tokens: int = 256
    llm_timeout_seconds: float = 15.0
    llm_chat_path: str = "/v2/chat/completions"
    context_window_size: int = 10
    prompts_store_path: str = "data/prompts.json"
    knowledge_store_path: str = "data/knowledge_store.json"
    evaluation_store_path: str = "data/evaluation_store.json"
    sqlite_db_path: str = "data/diya_local.db"
    max_upload_size_bytes: int = 5 * 1024 * 1024
    chunk_size: int = 500
    chunk_overlap: int = 100
    retrieval_top_k: int = 3
    retrieval_min_score: float = 0.40
    embedding_provider: str = "hashing"
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_batch_size: int = 32
    embedding_device: str = "cpu"
    embedding_allow_download: bool = False
    reranker_enabled: bool = False
    reranker_model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    reranker_allow_download: bool = False
    retrieval_candidate_limit: int = 20
    max_rag_context_chars: int = 1800
    sarvam_api_key: str = ""
    sarvam_webhook_secret: str = ""
    sarvam_base_url: str = "https://api.sarvam.ai"
    sarvam_timeout_seconds: float = 10.0
    sarvam_max_retries: int = 2
    # Sarvam Voice Agents platform: real calls and their recordings.
    sarvam_apps_url: str = "https://apps.sarvam.ai"
    sarvam_org_id: str = ""
    sarvam_workspace_id: str = ""
    sarvam_app_id: str = ""
    sarvam_campaign_id: str = ""
    sarvam_outbound_enabled: bool = False  # real, billable calls
    sarvam_sync_seconds: int = 60
    sarvam_sync_days: int = 7
    storage_backend: str = "sqlite"
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""
    session_ttl_seconds: int = 3600
    cookie_secure: bool = False
    login_max_attempts: int = 5
    login_lockout_seconds: int = 300
    local_owner_bootstrap_username: str = ""
    local_owner_bootstrap_email: str = ""
    local_owner_bootstrap_password: str = ""
    cors_origins: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> List[str]:
        """Allow comma-separated CORS origins in environment variables."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        return []


class EnvironmentConfigError(ValueError):
    """Raised when runtime environment configuration fails safety validation."""


_PLACEHOLDER_MARKERS = ("your-", "<", ">", "changeme", "replace-me", "placeholder")


def _is_missing_or_placeholder(value: str) -> bool:
    cleaned = value.strip().lower()
    if not cleaned:
        return True
    return any(marker in cleaned for marker in _PLACEHOLDER_MARKERS)


def validate_runtime_environment(settings: Settings) -> None:
    """Validate environment separation and fail closed on unsafe configuration."""
    allowed_envs = {"development", "isolated_dev", "staging", "production"}
    if settings.app_env not in allowed_envs:
        raise EnvironmentConfigError(
            f"Unsupported APP_ENV '{settings.app_env}'. Allowed: {sorted(allowed_envs)}."
        )

    allowed_backends = {"sqlite", "supabase"}
    if settings.storage_backend not in allowed_backends:
        raise EnvironmentConfigError(
            f"Unsupported STORAGE_BACKEND '{settings.storage_backend}'."
        )

    if settings.storage_backend == "supabase":
        if settings.app_env == "development":
            raise EnvironmentConfigError(
                "STORAGE_BACKEND=supabase is not allowed in APP_ENV=development; use isolated_dev or staging."
            )
        for field_name, val in (
            ("SUPABASE_URL", settings.supabase_url),
            ("SUPABASE_SERVICE_ROLE_KEY", settings.supabase_service_role_key),
            ("SUPABASE_JWT_SECRET", settings.supabase_jwt_secret),
        ):
            if _is_missing_or_placeholder(val):
                raise EnvironmentConfigError(
                    f"{field_name} must be configured with a non-placeholder value when STORAGE_BACKEND=supabase."
                )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
