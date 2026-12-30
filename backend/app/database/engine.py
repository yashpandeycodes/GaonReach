"""Application-scoped SQLAlchemy 2.x AsyncEngine factory and pooling configuration."""

from __future__ import annotations

import asyncio
import logging
import sys
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import Settings
from app.core.logging import LOGGER_NAME

logger = logging.getLogger(LOGGER_NAME)


def selector_loop_factory() -> asyncio.AbstractEventLoop:
    """Return a SelectorEventLoop required by psycopg3 async on Windows."""
    if sys.platform == "win32":
        return asyncio.SelectorEventLoop()
    return asyncio.new_event_loop()


def build_engine_kwargs(settings: Settings) -> dict[str, Any]:
    """Build conservative Session-pooler-safe AsyncEngine keyword arguments."""
    return {
        "pool_size": settings.db_pool_size,
        "max_overflow": settings.db_max_overflow,
        "pool_timeout": settings.db_pool_timeout,
        "pool_recycle": settings.db_pool_recycle,
        "pool_pre_ping": True,
        "connect_args": {
            "connect_timeout": settings.db_connect_timeout,
        },
        # Never enable SQLAlchemy echo with raw bind params in shared logs
        "echo": False,
    }


def _normalize_async_psycopg_url(raw_url: str) -> str:
    """Ensure postgresql:// URLs explicitly select SQLAlchemy's native psycopg3 dialect."""
    if raw_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + raw_url[len("postgresql://") :]
    if raw_url.startswith("postgresql+psycopg://"):
        return raw_url
    raise ValueError("Unsupported database URL scheme; expected postgresql+psycopg.")


def create_db_engine(settings: Settings) -> AsyncEngine | None:
    """Create a lazy application-scoped AsyncEngine without opening immediate connections.

    Returns None when DATABASE_URL is not configured.
    Respects all SSL query parameters (e.g. sslmode=verify-full, sslrootcert) in DATABASE_URL.
    """
    if settings.database_url is None:
        return None

    try:
        async_url = _normalize_async_psycopg_url(
            settings.database_url.get_secret_value().strip()
        )
        engine = create_async_engine(async_url, **build_engine_kwargs(settings))
    except Exception as exc:
        # Never log raw connection strings or exception text that could contain URLs
        logger.error(
            "Failed to initialize SQLAlchemy AsyncEngine",
            extra={
                "event": "db_engine_init_failed",
                "error_type": type(exc).__name__,
            },
        )
        raise ValueError(
            f"Database engine initialization failed ({type(exc).__name__})."
        ) from None

    return engine
