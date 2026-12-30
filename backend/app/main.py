"""GaonReach FastAPI application factory and entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.exception_handlers import (
    UnhandledExceptionMiddleware,
    register_exception_handlers,
)
from app.core.logging import configure_logging
from app.database.engine import create_db_engine
from app.database.session import create_session_factory
from app.integrations.supabase_auth import SupabaseAuthClient
from app.integrations.supabase_storage import SupabaseStorageClient
from app.middleware.request_id import RequestIdMiddleware
from app.schemas.errors import ErrorResponse


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the modular GaonReach FastAPI application."""
    resolved_settings = settings if settings is not None else get_settings()
    logger = configure_logging(resolved_settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db_engine = create_db_engine(resolved_settings)
        auth_client = SupabaseAuthClient(resolved_settings)
        storage_client = SupabaseStorageClient(resolved_settings)
        app.state.db_engine = db_engine
        app.state.db_sessionmaker = (
            create_session_factory(db_engine) if db_engine is not None else None
        )
        app.state.supabase_auth_client = auth_client
        app.state.supabase_storage_client = storage_client
        logger.info(
            "Starting GaonReach backend",
            extra={
                "event": "startup",
                "environment": resolved_settings.app_env,
                "database_configured": db_engine is not None,
                "auth_configured": auth_client.is_configured,
                "storage_configured": storage_client.is_configured,
            },
        )
        try:
            yield
        finally:
            await storage_client.aclose()
            await auth_client.aclose()
            if db_engine is not None:
                await db_engine.dispose()
            app.state.supabase_storage_client = None
            app.state.supabase_auth_client = None
            app.state.db_engine = None
            app.state.db_sessionmaker = None
            logger.info(
                "Shutting down GaonReach backend",
                extra={"event": "shutdown"},
            )

    app = FastAPI(
        title=resolved_settings.app_name,
        description=(
            "AI-Powered Rural Last-Mile Reachability and Emergency Route Intelligence API."
        ),
        version=resolved_settings.app_version,
        debug=resolved_settings.debug,
        openapi_url="/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
        responses={
            422: {
                "description": "Validation error.",
                "model": ErrorResponse,
            }
        },
    )
    app.state.settings = resolved_settings
    app.state.db_engine = None
    app.state.db_sessionmaker = None
    app.state.supabase_auth_client = None
    app.state.supabase_storage_client = None

    register_exception_handlers(app)

    # Registration order is inside-out:
    # CORSMiddleware (outermost) -> RequestIdMiddleware -> UnhandledExceptionMiddleware -> Router
    app.add_middleware(UnhandledExceptionMiddleware)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    app.include_router(api_v1_router, prefix=resolved_settings.api_v1_prefix)
    return app


app = create_app()
