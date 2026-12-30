"""Tests for database settings, AsyncEngine lifecycle, pooling, and isolation."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings
from app.database.engine import build_engine_kwargs, create_db_engine
from app.main import create_app


def test_database_settings_defaults_and_validation() -> None:
    settings = Settings(_env_file=None)
    assert settings.database_url is None
    assert settings.migration_database_url is None
    assert settings.db_pool_size == 3
    assert settings.db_max_overflow == 2
    assert settings.db_pool_timeout == 10
    assert settings.db_pool_recycle == 900
    assert settings.db_connect_timeout == 10
    assert settings.db_health_timeout == 5

    configured = Settings(
        _env_file=None,
        database_url=(
            "postgresql+psycopg://demo:secretpwd@pooler.local:5432/postgres"
            "?sslmode=verify-full&sslrootcert=D:/GaonReach/backend/prod-ca-2021.crt"
        ),
        migration_database_url="",
    )
    assert configured.database_url is not None
    assert configured.migration_database_url is None
    assert "secretpwd" not in repr(configured)

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None, database_url="mysql://user:topsecret@host/db")
    assert "topsecret" not in str(exc_info.value)

    with pytest.raises(ValidationError):
        Settings(_env_file=None, db_pool_size=0)

    with pytest.raises(ValidationError):
        Settings(_env_file=None, db_health_timeout=0)


def test_engine_creation_is_lazy_and_preserves_ssl_params() -> None:
    assert create_db_engine(Settings(_env_file=None)) is None

    settings = Settings(
        _env_file=None,
        database_url=(
            "postgresql+psycopg://user:pwd@127.0.0.1:59999/postgres"
            "?sslmode=verify-full&sslrootcert=D:/GaonReach/backend/prod-ca-2021.crt"
        ),
    )
    kwargs = build_engine_kwargs(settings)
    assert kwargs["pool_size"] == 3
    assert kwargs["max_overflow"] == 2
    assert kwargs["pool_timeout"] == 10
    assert kwargs["pool_recycle"] == 900
    assert kwargs["pool_pre_ping"] is True
    assert kwargs["connect_args"]["connect_timeout"] == 10

    # Must not attempt a network connection during lazy engine creation
    engine = create_db_engine(settings)
    assert isinstance(engine, AsyncEngine)
    assert engine.url.query.get("sslmode") == "verify-full"
    assert engine.url.query.get("sslrootcert") == "D:/GaonReach/backend/prod-ca-2021.crt"


def test_lifespan_disposes_independent_app_engines() -> None:
    settings_a = Settings(
        _env_file=None,
        app_env="test",
        database_url="postgresql+psycopg://u1:p1@127.0.0.1:59998/db1?sslmode=verify-full",
    )
    settings_b = Settings(
        _env_file=None,
        app_env="test",
        database_url="postgresql+psycopg://u2:p2@127.0.0.1:59997/db2?sslmode=verify-full",
    )

    app_a = create_app(settings=settings_a)
    app_b = create_app(settings=settings_b)

    with patch.object(AsyncEngine, "dispose", new=AsyncMock()) as mock_dispose:
        with TestClient(app_a):
            engine_a = app_a.state.db_engine
            assert engine_a is not None
            with TestClient(app_b):
                engine_b = app_b.state.db_engine
                assert engine_b is not None
                assert engine_a is not engine_b
                assert app_a.state.db_sessionmaker is not app_b.state.db_sessionmaker
        assert mock_dispose.await_count == 2
        assert app_a.state.db_engine is None
        assert app_b.state.db_engine is None
