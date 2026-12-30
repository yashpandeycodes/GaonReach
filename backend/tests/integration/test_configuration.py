"""Tests for centralized Pydantic Settings v2 configuration loading and validation."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings, load_settings


def test_default_development_settings_work_without_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for var in (
        "APP_NAME",
        "APP_ENV",
        "DEBUG",
        "API_V1_PREFIX",
        "DATABASE_URL",
        "MIGRATION_DATABASE_URL",
        "SUPABASE_URL",
        "SUPABASE_PUBLISHABLE_KEY",
        "SUPABASE_SECRET_KEY",
        "CORS_ORIGINS",
        "LOG_LEVEL",
    ):
        monkeypatch.delenv(var, raising=False)

    settings = load_settings(env_file=None)
    assert settings.app_name == "GaonReach"
    assert settings.app_env == "development"
    assert settings.debug is False
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.database_url is None
    assert settings.supabase_url is None
    assert settings.cors_origins == ["http://localhost:3000"]
    assert settings.log_level == "INFO"


def test_env_file_loads_and_env_vars_take_precedence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "APP_NAME=FromEnvFile",
                "APP_ENV=staging",
                "DATABASE_URL=",
                "SUPABASE_URL=",
                'CORS_ORIGINS=["http://localhost:3000","https://staging.example.org"]',
                "LOG_LEVEL=debug",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("APP_NAME", "FromOSEnv")

    # Simulate running from outside backend/ directory
    monkeypatch.chdir(tmp_path)
    settings = load_settings(env_file=env_file)

    assert settings.app_name == "FromOSEnv"
    assert settings.app_env == "staging"
    assert settings.database_url is None
    assert settings.supabase_url is None
    assert settings.cors_origins == [
        "http://localhost:3000",
        "https://staging.example.org",
    ]
    assert settings.log_level == "DEBUG"


def test_production_debug_mode_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", debug=True)


def test_invalid_cors_and_environment_values_fail_validation() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins=["*"])

    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins=["ftp://invalid.local"])

    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="invalid_env")  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        Settings(_env_file=None, api_v1_prefix="api/v1")


def test_secrets_are_masked_in_repr() -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql://user:supersecret@db.local:5432/gaonreach",
        supabase_secret_key="sb-secret-token-value",
    )
    rendered = repr(settings)
    assert "supersecret" not in rendered
    assert "sb-secret-token-value" not in rendered
