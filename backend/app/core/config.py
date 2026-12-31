"""Centralized typed application configuration using Pydantic Settings v2."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_ENV_FILE = BACKEND_DIR / ".env"

AppEnvironment = Literal["development", "staging", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    """Typed GaonReach backend runtime settings.

    Precedence (highest to lowest):
        1. Explicit keyword arguments passed to Settings(...)
        2. OS environment variables
        3. backend/.env (when present)
        4. Safe development defaults
    """

    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        hide_input_in_errors=True,
    )

    app_name: str = Field(default="GaonReach", min_length=1, max_length=100)
    app_version: str = Field(default="0.1.0", min_length=1, max_length=32)
    app_env: AppEnvironment = Field(default="development")
    debug: bool = Field(default=False)
    api_v1_prefix: str = Field(default="/api/v1")

    database_url: SecretStr | None = Field(default=None)
    migration_database_url: SecretStr | None = Field(default=None)

    db_pool_size: int = Field(default=3, ge=1, le=20)
    db_max_overflow: int = Field(default=2, ge=0, le=20)
    db_pool_timeout: int = Field(default=10, ge=1, le=60)
    db_pool_recycle: int = Field(default=900, ge=60, le=7200)
    db_connect_timeout: int = Field(default=10, ge=1, le=60)
    db_health_timeout: int = Field(default=5, ge=1, le=30)

    supabase_url: AnyHttpUrl | None = Field(default=None)
    supabase_publishable_key: SecretStr | None = Field(default=None)
    supabase_secret_key: SecretStr | None = Field(default=None)
    supabase_storage_bucket: str = Field(default="road-reports", min_length=1, max_length=63)
    auth_request_timeout: float = Field(default=5.0, ge=0.5, le=30.0)
    auth_require_confirmed_email: bool = Field(default=True)
    auth_max_token_length: int = Field(default=8192, ge=256, le=32768)
    storage_request_timeout: float = Field(default=10.0, ge=0.5, le=60.0)
    media_max_size_bytes: int = Field(default=10485760, ge=1024, le=10485760)
    media_upload_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    media_signed_url_ttl_seconds: int = Field(default=900, ge=60, le=3600)

    # Phase 6 AI provider configuration (Member 3 env var names)
    gemini_api_key: SecretStr | None = Field(default=None)
    gaonreach_vision_model: str = Field(default="gemini-3-flash-preview", min_length=1, max_length=100)
    gaonreach_vision_timeout_seconds: float = Field(default=30.0, ge=1.0, le=120.0)
    gaonreach_speech_model: str = Field(default="gemini-3-flash-preview", min_length=1, max_length=100)
    gaonreach_speech_timeout_seconds: float = Field(default=45.0, ge=1.0, le=180.0)
    fire_truck_allow_provisional_profile: bool = Field(default=False)

    # Phase 7 GIS scenarios & routing dataset path override
    gis_scenarios_dir: str | None = Field(default=None)

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )
    log_level: LogLevel = Field(default="INFO")

    @field_validator(
        "database_url",
        "migration_database_url",
        "supabase_url",
        "supabase_publishable_key",
        "supabase_secret_key",
        "gemini_api_key",
        "gis_scenarios_dir",
        mode="before",
    )
    @classmethod
    def _empty_string_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @field_validator("database_url", "migration_database_url", mode="after")
    @classmethod
    def _validate_database_url_scheme(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        raw = value.get_secret_value().strip()
        if not (
            raw.startswith("postgresql+psycopg://")
            or raw.startswith("postgresql://")
        ):
            # Never include the secret URL value in validation error messages.
            raise ValueError(
                "Database URL must use the 'postgresql+psycopg://' or 'postgresql://' scheme."
            )
        return value

    @field_validator("app_env", mode="before")
    @classmethod
    def _normalize_app_env(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("api_v1_prefix", mode="after")
    @classmethod
    def _validate_api_prefix(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            raise ValueError("API_V1_PREFIX must start with '/'.")
        if len(cleaned) > 1 and cleaned.endswith("/"):
            cleaned = cleaned.rstrip("/")
        return cleaned

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Any) -> Any:
        if value is None:
            return ["http://localhost:3000"]
        if isinstance(value, str):
            stripped = value.strip()
            if stripped == "":
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if not isinstance(parsed, list):
                    raise ValueError("CORS_ORIGINS JSON value must be a list.")
                return parsed
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return value

    @field_validator("cors_origins", mode="after")
    @classmethod
    def _validate_cors_origins(cls, origins: list[str]) -> list[str]:
        validated: list[str] = []
        for origin in origins:
            item = origin.strip().rstrip("/")
            if not item:
                continue
            if item == "*":
                raise ValueError(
                    "Wildcard '*' is not permitted in CORS_ORIGINS; specify explicit origins."
                )
            if not (item.startswith("http://") or item.startswith("https://")):
                raise ValueError(
                    f"Invalid CORS origin {origin!r}; must start with http:// or https://."
                )
            validated.append(item)
        return validated

    @field_validator("supabase_url", mode="after")
    @classmethod
    def _validate_supabase_url(cls, value: AnyHttpUrl | None) -> AnyHttpUrl | None:
        if value is None:
            return None
        if value.scheme != "https":
            raise ValueError("SUPABASE_URL must use the 'https://' scheme.")
        if value.username or value.password or value.query or value.fragment:
            raise ValueError(
                "SUPABASE_URL must be a bare project origin without credentials, query, or fragment."
            )
        if value.path not in ("", "/"):
            raise ValueError("SUPABASE_URL must be a bare project origin without a URL path.")
        host = (value.host or "").strip().lower()
        allowed_suffixes = (".supabase.co", ".supabase.com")
        matched_suffix = next((s for s in allowed_suffixes if host.endswith(s)), None)
        if not host or matched_suffix is None or len(host) <= len(matched_suffix):
            raise ValueError(
                "SUPABASE_URL must target a verified '*.supabase.co' or '*.supabase.com' origin."
            )
        return value

    @field_validator("supabase_storage_bucket", mode="after")
    @classmethod
    def _validate_storage_bucket(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned:
            raise ValueError("SUPABASE_STORAGE_BUCKET must be a safe single-segment bucket name.")
        return cleaned

    @property
    def is_auth_configured(self) -> bool:
        """Return True when both Supabase Auth URL and publishable key are configured."""
        return self.supabase_url is not None and self.supabase_publishable_key is not None

    @property
    def is_storage_configured(self) -> bool:
        """Return True when Supabase project URL, secret key, and bucket are configured."""
        return (
            self.supabase_url is not None
            and self.supabase_secret_key is not None
            and bool(self.supabase_storage_bucket.strip())
        )

    @property
    def resolved_gis_scenarios_dir(self) -> Path:
        """Return configured runtime scenarios directory or canonical repository path."""
        if self.gis_scenarios_dir is not None and self.gis_scenarios_dir.strip():
            return Path(self.gis_scenarios_dir.strip())
        return REPO_ROOT / "datasets" / "gis" / "scenarios"

    @model_validator(mode="after")
    def _validate_environment_constraints(self) -> Settings:
        if self.app_env == "production" and self.debug:
            raise ValueError("DEBUG cannot be true when APP_ENV is 'production'.")
        return self


def load_settings(
    env_file: Path | str | tuple[Path | str, ...] | None = (REPO_ROOT / ".env", DEFAULT_ENV_FILE),
) -> Settings:
    """Load settings explicitly without relying on global cached state."""
    if env_file is None:
        return Settings(_env_file=None)
    if isinstance(env_file, tuple):
        return Settings(_env_file=tuple(Path(p) for p in env_file))
    return Settings(_env_file=Path(env_file))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime Settings instance."""
    return load_settings()
