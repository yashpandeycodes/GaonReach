"""Application-scoped SQLAlchemy 2.x AsyncEngine factory and pooling configuration."""

from __future__ import annotations

import asyncio
import logging
import ssl
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import Settings
from app.core.logging import LOGGER_NAME

logger = logging.getLogger(LOGGER_NAME)


def selector_loop_factory() -> asyncio.AbstractEventLoop:
    """Return a SelectorEventLoop required by psycopg3 async on Windows."""
    if sys.platform == "win32":
        return asyncio.SelectorEventLoop()
    return asyncio.new_event_loop()


def build_engine_kwargs(settings: Settings, *, use_asyncpg: bool = False) -> dict[str, Any]:
    """Build conservative Session-pooler-safe AsyncEngine keyword arguments."""
    connect_args: dict[str, Any] = (
        {"timeout": settings.db_connect_timeout}
        if use_asyncpg
        else {"connect_timeout": settings.db_connect_timeout, "prepare_threshold": None}
    )
    return {
        "pool_size": settings.db_pool_size,
        "max_overflow": settings.db_max_overflow,
        "pool_timeout": settings.db_pool_timeout,
        "pool_recycle": settings.db_pool_recycle,
        "pool_pre_ping": True,
        "connect_args": connect_args,
        # Never enable SQLAlchemy echo with raw bind params in shared logs
        "echo": False,
    }


def _normalize_async_psycopg_url(raw_url: str) -> str:
    """Ensure postgresql:// URLs explicitly select SQLAlchemy's native psycopg3 dialect.

    Also strips a configured sslrootcert query parameter if that file does not exist
    in the runtime container (e.g., Railway/Render Linux), downgrading verify-ca /
    verify-full to sslmode=require so TLS stays enabled without crashing with OperationalError.
    """
    if raw_url.startswith("postgresql://"):
        normalized = "postgresql+psycopg://" + raw_url[len("postgresql://") :]
    elif raw_url.startswith("postgresql+psycopg://"):
        normalized = raw_url
    else:
        raise ValueError("Unsupported database URL scheme; expected postgresql+psycopg.")

    parsed = urlparse(normalized)
    qs = parse_qs(parsed.query, keep_blank_values=True)
    sslrootcert = (qs.get("sslrootcert", [""])[0] or "").strip()
    if sslrootcert and not Path(sslrootcert).is_file():
        logger.warning(
            "Configured sslrootcert file not found in container; stripping sslrootcert and using sslmode=require.",
            extra={"event": "db_ssl_ca_missing"},
        )
        qs.pop("sslrootcert", None)
        sslmode = (qs.get("sslmode", [""])[0] or "").lower()
        if sslmode in ("verify-ca", "verify-full", ""):
            qs["sslmode"] = ["require"]
        new_query = urlencode(qs, doseq=True)
        normalized = urlunparse(parsed._replace(query=new_query))
    return normalized


def _build_asyncpg_url_and_ssl(raw_url: str) -> tuple[str, Any]:
    """Convert a libpq-style Postgres URL into an asyncpg URL + SSL context."""
    stripped = raw_url
    for prefix in ("postgresql+psycopg://", "postgresql+asyncpg://", "postgresql://"):
        if stripped.startswith(prefix):
            stripped = "postgresql://" + stripped[len(prefix) :]
            break
    parsed = urlparse(stripped)
    qs = parse_qs(parsed.query)
    sslmode = (qs.get("sslmode", [""])[0] or "").lower()
    sslrootcert = qs.get("sslrootcert", [""])[0] or ""

    ssl_arg: Any = None
    if sslrootcert and Path(sslrootcert).is_file():
        ssl_arg = ssl.create_default_context(cafile=sslrootcert)
    elif sslmode in ("require", "verify-ca", "verify-full"):
        ctx = ssl.create_default_context()
        if sslmode == "require" or sslrootcert:
            logger.warning(
                "Configured sslrootcert file not found locally; using TLS encryption without local CA verification.",
                extra={"event": "db_ssl_ca_missing"},
            )
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        ssl_arg = ctx

    asyncpg_url = urlunparse(parsed._replace(scheme="postgresql+asyncpg", query=""))
    return asyncpg_url, ssl_arg


def create_db_engine(settings: Settings) -> AsyncEngine | None:
    """Create a lazy application-scoped AsyncEngine without opening immediate connections.

    Returns None when DATABASE_URL is not configured.
    Uses psycopg3 when available, and falls back to asyncpg if psycopg's native
    libpq DLL is unavailable or blocked (e.g., Windows Application Control).
    """
    if settings.database_url is None:
        return None

    raw_url = settings.database_url.get_secret_value().strip()
    try:
        async_url = _normalize_async_psycopg_url(raw_url)
        return create_async_engine(async_url, **build_engine_kwargs(settings, use_asyncpg=False))
    except ImportError:
        logger.warning(
            "psycopg3 unavailable; falling back to asyncpg driver",
            extra={"event": "db_driver_fallback", "driver": "asyncpg"},
        )
        try:
            asyncpg_url, ssl_arg = _build_asyncpg_url_and_ssl(raw_url)
            kwargs = build_engine_kwargs(settings, use_asyncpg=True)
            if ssl_arg is not None:
                kwargs["connect_args"]["ssl"] = ssl_arg
            return create_async_engine(asyncpg_url, **kwargs)
        except Exception as exc:
            logger.error(
                "Failed to initialize SQLAlchemy AsyncEngine with asyncpg fallback",
                extra={"event": "db_engine_init_failed", "error_type": type(exc).__name__},
            )
            raise ValueError(
                f"Database engine initialization failed ({type(exc).__name__})."
            ) from None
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
