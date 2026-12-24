"""Tests for Stage 6C-0 isolated development environment, mock Supabase, and startup checks."""

from pathlib import Path

import httpx
import pytest

from app.core.config import (
    EnvironmentConfigError,
    Settings,
    validate_runtime_environment,
)


def test_local_default_environment_passes_without_prod_credentials() -> None:
    settings = Settings()
    validate_runtime_environment(settings)
    assert settings.app_env == "development"
    assert settings.storage_backend == "sqlite"
    assert settings.ai_provider == "mock"
    assert settings.supabase_url == ""
    assert settings.supabase_service_role_key == ""


def test_supabase_backend_fails_closed_on_dev_or_missing_secrets() -> None:
    dev_supabase = Settings(app_env="development", storage_backend="supabase")
    with pytest.raises(EnvironmentConfigError, match="APP_ENV=development"):
        validate_runtime_environment(dev_supabase)

    missing = Settings(app_env="isolated_dev", storage_backend="supabase")
    with pytest.raises(EnvironmentConfigError, match="SUPABASE_URL"):
        validate_runtime_environment(missing)

    placeholder = Settings(
        app_env="isolated_dev",
        storage_backend="supabase",
        supabase_url="https://your-isolated-dev-project.supabase.co",
        supabase_service_role_key="your-isolated-dev-service-role-key-placeholder",
        supabase_jwt_secret="your-isolated-dev-jwt-secret-placeholder",
    )
    with pytest.raises(EnvironmentConfigError, match="SUPABASE_URL"):
        validate_runtime_environment(placeholder)


@pytest.mark.anyio
async def test_mock_supabase_connection_failure_and_timeout() -> None:
    def fail_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Simulated Supabase connection failure")

    def timeout_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Simulated Supabase timeout")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(fail_handler), timeout=1.0
    ) as fail_client:
        with pytest.raises(httpx.ConnectError):
            await fail_client.get("https://mock-isolated.supabase.co/rest/v1/")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(timeout_handler), timeout=1.0
    ) as timeout_client:
        with pytest.raises(httpx.ReadTimeout):
            await timeout_client.get("https://mock-isolated.supabase.co/rest/v1/")


def test_env_templates_contain_no_real_secrets() -> None:
    backend_dir = Path(__file__).resolve().parent.parent
    for fname in (".env.example", ".env.isolated.example"):
        content = (backend_dir / fname).read_text(encoding="utf-8")
        assert "SUPABASE_URL" in content
        assert "eyJ" not in content
        assert "sk_" not in content
