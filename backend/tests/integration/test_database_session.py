"""Tests for async database session isolation, cleanup, and rollback behavior."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import APIRouter, Depends, Request
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.database.session import get_db_session, session_scope
from app.main import create_app


def test_get_db_session_returns_503_when_unconfigured(test_settings: Settings) -> None:
    app = create_app(settings=test_settings)
    router = APIRouter()

    @router.get("/_test/session-needed")
    async def _needs_session(session: AsyncSession = Depends(get_db_session)) -> dict:
        return {"ok": True}

    app.include_router(router)
    with TestClient(app) as c:
        resp = c.get("/_test/session-needed")
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_session_scope_rolls_back_on_exception_and_never_autocommits() -> None:
    async def _run() -> None:
        mock_session = AsyncMock(spec=AsyncSession)
        mock_cm = MagicMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_cm.__aexit__ = AsyncMock(return_value=False)
        factory = MagicMock(return_value=mock_cm)

        # Normal path: no automatic commit
        async with session_scope(factory) as s:
            assert s is mock_session
        mock_session.commit.assert_not_awaited()
        mock_session.rollback.assert_not_awaited()
        mock_cm.__aexit__.assert_awaited_once()

        # Exception path: explicit rollback and clean exit
        mock_session.reset_mock()
        mock_cm.__aexit__.reset_mock()
        with pytest.raises(RuntimeError):
            async with session_scope(factory):
                raise RuntimeError("boom")
        mock_session.rollback.assert_awaited_once()
        mock_session.commit.assert_not_awaited()
        mock_cm.__aexit__.assert_awaited_once()

    asyncio.run(_run())


def test_get_db_session_yields_independent_sessions_per_request() -> None:
    async def _run() -> None:
        created_sessions: list[AsyncMock] = []

        def _make_factory_cm():
            sess = AsyncMock(spec=AsyncSession)
            created_sessions.append(sess)
            cm = MagicMock()
            cm.__aenter__ = AsyncMock(return_value=sess)
            cm.__aexit__ = AsyncMock(return_value=False)
            return cm

        factory = MagicMock(side_effect=_make_factory_cm)
        req1 = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(db_sessionmaker=factory)))
        req2 = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(db_sessionmaker=factory)))

        gen1 = get_db_session(req1)  # type: ignore[arg-type]
        gen2 = get_db_session(req2)  # type: ignore[arg-type]
        s1 = await anext(gen1)
        s2 = await anext(gen2)
        assert s1 is not s2

        with pytest.raises(StopAsyncIteration):
            await anext(gen1)
        with pytest.raises(StopAsyncIteration):
            await anext(gen2)

        assert len(created_sessions) == 2

    asyncio.run(_run())
