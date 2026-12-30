"""Shared pytest path and fixture helpers for GaonReach integration tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
def test_settings() -> Settings:
    """Return isolated test Settings without reading local .env side effects."""
    return Settings(
        _env_file=None,
        app_name="GaonReach",
        app_env="test",
        debug=False,
        cors_origins=["http://localhost:3000"],
        log_level="INFO",
    )


@pytest.fixture
def client(test_settings: Settings) -> TestClient:
    """Provide a FastAPI TestClient running lifespan hooks cleanly."""
    app = create_app(settings=test_settings)
    with TestClient(app) as test_client:
        yield test_client
