"""Offline tests for Bearer extraction, RBAC dependencies, GET /api/v1/users/me, and contracts."""

from __future__ import annotations

import asyncio
import logging
import sys
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "contracts" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from app.api.dependencies.auth import (  # noqa: E402
    get_current_active_user,
    get_current_user,
    require_administrator,
    require_citizen,
    require_emergency_responder,
    require_responder_or_administrator,
)
from app.core.config import Settings  # noqa: E402
from app.core.logging import LOGGER_NAME  # noqa: E402
from app.integrations.supabase_auth import SupabaseAuthClient, VerifiedSupabaseIdentity  # noqa: E402
from app.main import create_app  # noqa: E402
from app.repositories.profile import ProfileRecord  # noqa: E402
from app.services.auth import AuthenticatedUser  # noqa: E402
from validate_contracts import validate_example_with_schema  # noqa: E402


_SCHEMA_CACHE: tuple | None = None


def _validate_contract(payload: dict[str, Any], schema_filename: str) -> None:
    global _SCHEMA_CACHE
    if _SCHEMA_CACHE is None:
        from validate_contracts import load_schema_registry

        _SCHEMA_CACHE = load_schema_registry()
    schemas, registry = _SCHEMA_CACHE
    validate_example_with_schema(
        payload, schema_filename, None, schemas=schemas, registry=registry
    )


def _auth_app(
    *,
    token_to_identity: dict[str, VerifiedSupabaseIdentity] | None = None,
    profiles_by_id: dict[uuid.UUID, ProfileRecord] | None = None,
    auth_configured: bool = True,
    db_configured: bool = True,
    transport: httpx.AsyncBaseTransport | None = None,
):
    settings = Settings(
        _env_file=None,
        app_env="test",
        SUPABASE_URL="https://demo-proj.supabase.co" if auth_configured else None,
        SUPABASE_PUBLISHABLE_KEY="sb_pub_test_001" if auth_configured else None,
        AUTH_MAX_TOKEN_LENGTH=512,
    )
    app = create_app(settings=settings)
    id_map = token_to_identity or {}
    prof_store = profiles_by_id if profiles_by_id is not None else {}

    def _default_handler(req: httpx.Request) -> httpx.Response:
        auth_h = req.headers.get("authorization", "")
        tok = auth_h[7:] if auth_h.startswith("Bearer ") else ""
        ident = id_map.get(tok)
        if ident is None:
            return httpx.Response(401, json={"msg": "invalid JWT"})
        return httpx.Response(
            200,
            json={
                "id": str(ident.user_id),
                "email": ident.email,
                "email_confirmed_at": "2026-12-30T04:00:00Z",
                "is_anonymous": False,
                "user_metadata": {"display_name": ident.display_name_candidate or ""},
            },
        )

    @asynccontextmanager
    async def _fake_session_scope(_factory):
        yield MagicMock()

    return app, SupabaseAuthClient(
        settings, transport=transport or httpx.MockTransport(_default_handler)
    ), prof_store, db_configured, _fake_session_scope


@pytest.fixture
def patched_env(monkeypatch: pytest.MonkeyPatch):
    """Attach a patched app with isolated mock Supabase Auth client and in-memory ProfileRepository."""
    created_apps = []

    def _build(**kwargs):
        app, auth_client, prof_store, db_ok, scope_fn = _auth_app(**kwargs)

        async def _fake_get_by_id(_session, uid: uuid.UUID):
            return prof_store.get(uid)

        async def _fake_provision(_session, *, user_id: uuid.UUID, display_name: str, preferred_language: str | None = None):
            if user_id in prof_store:
                return prof_store[user_id], False
            now = datetime(2026, 12, 30, 5, 30, tzinfo=timezone.utc)
            rec = ProfileRecord(
                id=user_id,
                display_name=display_name,
                role="citizen",
                status="active",
                village_id=None,
                village_code=None,
                preferred_language=preferred_language,
                created_at=now,
                updated_at=now,
            )
            prof_store[user_id] = rec
            return rec, True

        monkeypatch.setattr("app.repositories.profile.ProfileRepository.get_by_id_with_village", AsyncMock(side_effect=_fake_get_by_id))
        monkeypatch.setattr("app.repositories.profile.ProfileRepository.provision_citizen_if_missing", AsyncMock(side_effect=_fake_provision))
        monkeypatch.setattr("app.database.session.session_scope", scope_fn)

        created_apps.append((app, auth_client, db_ok))
        return app, auth_client, prof_store

    return _build


def _start_client(app, auth_client: SupabaseAuthClient, *, db_ok: bool = True) -> TestClient:
    tc = TestClient(app, raise_server_exceptions=False)
    tc.__enter__()
    app.state.supabase_auth_client = auth_client
    app.state.db_sessionmaker = MagicMock() if db_ok else None
    return tc


def test_bearer_header_edge_cases_and_mock_headers_rejected(patched_env) -> None:
    app, auth_client, _ = patched_env()
    tc = _start_client(app, auth_client)
    try:
        # Missing, empty, unsupported scheme, missing token, malformed chars, oversized, duplicate, query param
        for headers in (
            {},
            {"Authorization": ""},
            {"Authorization": "Basic dXNlcjpwYXNz"},
            {"Authorization": "Bearer"},
            {"Authorization": "Bearer    "},
            {"Authorization": "Bearer bad token with spaces"},
            {"Authorization": "Bearer bad;token"},
            {"Authorization": "Bearer " + ("a" * 600)},
            {"X-User-ID": "2c8d8b74-3a91-4d49-8c3e-6b4e92b5f101", "X-Role": "administrator", "X-Admin": "true"},
        ):
            r = tc.get("/api/v1/users/me", headers=headers)
            assert r.status_code == 401
            assert r.headers.get("www-authenticate") == "Bearer"
            _validate_contract(r.json(), "errors.schema.json")
            assert r.json()["error"]["code"] == "UNAUTHENTICATED"

        # Query-parameter token rejected
        rq = tc.get("/api/v1/users/me?token=valid.jwt.token")
        assert rq.status_code == 401

        # Duplicate Authorization headers rejected (via raw ASGI AsyncClient header tuples)
        async def _send_dup() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://testserver",
            ) as dup_client:
                return await dup_client.get(
                    "/api/v1/users/me",
                    headers=[("Authorization", "Bearer tok1"), ("Authorization", "Bearer tok2")],
                )

        r_dup = asyncio.run(_send_dup())
        assert r_dup.status_code == 401
        assert r_dup.headers.get("www-authenticate") == "Bearer"
        _validate_contract(r_dup.json(), "errors.schema.json")
    finally:
        tc.__exit__(None, None, None)


def test_users_me_provisions_citizen_validates_contract_and_sets_no_store(
    patched_env,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)
    uid = uuid.UUID("2c8d8b74-3a91-4d49-8c3e-6b4e92b5f101")
    secret_jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ0ZXN0In0.sig_secret_999"
    ident = VerifiedSupabaseIdentity(
        user_id=uid,
        email="asha@example.org",
        email_confirmed=True,
        is_anonymous=False,
        display_name_candidate="Asha Devi",
    )
    app, auth_client, prof_store = patched_env(token_to_identity={secret_jwt: ident})
    tc = _start_client(app, auth_client)
    try:
        # Public /health remains accessible without authentication
        assert tc.get("/api/v1/health").status_code == 200

        # 1st authenticated request auto-provisions citizen profile
        r1 = tc.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {secret_jwt}", "X-Request-ID": "req-me-1"},
        )
        assert r1.status_code == 200
        assert r1.headers.get("cache-control") == "no-store"
        assert r1.headers.get("pragma") == "no-cache"
        assert r1.headers.get("x-request-id") == "req-me-1"

        body1 = r1.json()
        _validate_contract(body1, "auth.schema.json")
        assert body1["data"]["user_id"] == str(uid)
        assert body1["data"]["display_name"] == "Asha Devi"
        assert body1["data"]["role"] == "citizen"
        assert body1["data"]["village_id"] is None
        assert body1["data"]["status"] == "active"
        assert body1["meta"]["request_id"] == "req-me-1"
        assert secret_jwt not in r1.text

        # Repeat request preserves same profile cleanly
        r2 = tc.get("/api/v1/users/me", headers={"Authorization": f"Bearer {secret_jwt}"})
        assert r2.status_code == 200
        assert len(prof_store) == 1
    finally:
        tc.__exit__(None, None, None)

    assert secret_jwt not in caplog.text


def test_role_based_authorization_matrix_and_account_statuses(patched_env) -> None:
    uid_cit = uuid.UUID("11111111-1111-4111-8111-111111111111")
    uid_resp = uuid.UUID("22222222-2222-4222-8222-222222222222")
    uid_adm = uuid.UUID("33333333-3333-4333-8333-333333333333")
    uid_pend = uuid.UUID("44444444-4444-4444-8444-444444444444")
    uid_susp = uuid.UUID("55555555-5555-4555-8555-555555555555")
    now = datetime(2026, 12, 30, 5, 0, tzinfo=timezone.utc)

    tokens = {
        "tok_cit": VerifiedSupabaseIdentity(uid_cit, "c@example.org", True, False, "Cit"),
        "tok_resp": VerifiedSupabaseIdentity(uid_resp, "r@example.org", True, False, "Resp"),
        "tok_adm": VerifiedSupabaseIdentity(uid_adm, "a@example.org", True, False, "Adm"),
        "tok_pend": VerifiedSupabaseIdentity(uid_pend, "p@example.org", True, False, "Pend"),
        "tok_susp": VerifiedSupabaseIdentity(uid_susp, "s@example.org", True, False, "Susp"),
    }
    profiles = {
        uid_cit: ProfileRecord(uid_cit, "Cit", "citizen", "active", uuid.uuid4(), "V-001", "or", now, now),
        uid_resp: ProfileRecord(uid_resp, "Resp", "emergency_responder", "active", uuid.uuid4(), "V-001", "en", now, now),
        uid_adm: ProfileRecord(uid_adm, "Adm", "administrator", "active", uuid.uuid4(), "V-001", "en", now, now),
        uid_pend: ProfileRecord(uid_pend, "Pend", "citizen", "pending", None, None, None, now, now),
        uid_susp: ProfileRecord(uid_susp, "Susp", "administrator", "suspended", None, None, None, now, now),
    }
    app, auth_client, _ = patched_env(token_to_identity=tokens, profiles_by_id=profiles)

    # Test-only router proving RBAC without exposing demo routes in production app
    test_router = APIRouter()

    @test_router.get("/_test/active")
    async def _r_active(u: AuthenticatedUser = Depends(get_current_active_user)):
        return {"role": u.role.value}

    @test_router.get("/_test/citizen")
    async def _r_cit(u: AuthenticatedUser = Depends(require_citizen)):
        return {"role": u.role.value}

    @test_router.get("/_test/responder")
    async def _r_resp(u: AuthenticatedUser = Depends(require_emergency_responder)):
        return {"role": u.role.value}

    @test_router.get("/_test/admin")
    async def _r_adm(u: AuthenticatedUser = Depends(require_administrator)):
        return {"role": u.role.value}

    @test_router.get("/_test/privileged")
    async def _r_priv(u: AuthenticatedUser = Depends(require_responder_or_administrator)):
        return {"role": u.role.value}

    app.include_router(test_router)
    tc = _start_client(app, auth_client)
    try:
        # Citizen
        assert tc.get("/_test/citizen", headers={"Authorization": "Bearer tok_cit"}).status_code == 200
        assert tc.get("/_test/responder", headers={"Authorization": "Bearer tok_cit"}).status_code == 403
        assert tc.get("/_test/admin", headers={"Authorization": "Bearer tok_cit"}).status_code == 403
        assert tc.get("/_test/privileged", headers={"Authorization": "Bearer tok_cit"}).status_code == 403

        # Emergency responder
        assert tc.get("/_test/responder", headers={"Authorization": "Bearer tok_resp"}).status_code == 200
        assert tc.get("/_test/privileged", headers={"Authorization": "Bearer tok_resp"}).status_code == 200
        assert tc.get("/_test/admin", headers={"Authorization": "Bearer tok_resp"}).status_code == 403

        # Administrator (does NOT implicitly inherit citizen/responder-only routes)
        assert tc.get("/_test/admin", headers={"Authorization": "Bearer tok_adm"}).status_code == 200
        assert tc.get("/_test/privileged", headers={"Authorization": "Bearer tok_adm"}).status_code == 200
        assert tc.get("/_test/responder", headers={"Authorization": "Bearer tok_adm"}).status_code == 403
        assert tc.get("/_test/citizen", headers={"Authorization": "Bearer tok_adm"}).status_code == 403

        # Pending: allowed on /users/me (sees status=pending), blocked on active/role routes (403)
        me_pend = tc.get("/api/v1/users/me", headers={"Authorization": "Bearer tok_pend"})
        assert me_pend.status_code == 200
        assert me_pend.json()["data"]["status"] == "pending"
        _validate_contract(me_pend.json(), "auth.schema.json")
        r_pend_act = tc.get("/_test/active", headers={"Authorization": "Bearer tok_pend"})
        assert r_pend_act.status_code == 403
        _validate_contract(r_pend_act.json(), "errors.schema.json")

        # Suspended administrator denied on BOTH /users/me and privileged routes (403)
        for path in ("/api/v1/users/me", "/_test/active", "/_test/admin"):
            r_s = tc.get(path, headers={"Authorization": "Bearer tok_susp"})
            assert r_s.status_code == 403
            _validate_contract(r_s.json(), "errors.schema.json")
            assert r_s.json()["error"]["code"] == "FORBIDDEN"

        # Anonymous request denied (401)
        assert tc.get("/_test/admin").status_code == 401
    finally:
        tc.__exit__(None, None, None)


def test_auth_outage_db_outage_and_concurrent_requests_isolated(patched_env) -> None:
    # 1. Missing auth config returns 503 canonical error envelope
    app_no_auth, client_no_auth, _ = patched_env(auth_configured=False)
    tc_no_auth = _start_client(app_no_auth, client_no_auth)
    try:
        r_503 = tc_no_auth.get("/api/v1/users/me", headers={"Authorization": "Bearer some.jwt.tok"})
        assert r_503.status_code == 503
        _validate_contract(r_503.json(), "errors.schema.json")
        assert r_503.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    finally:
        tc_no_auth.__exit__(None, None, None)

    # 2. Database unavailable returns 503 canonical error envelope
    uid1 = uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
    uid2 = uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
    tokens = {
        "tok_a": VerifiedSupabaseIdentity(uid1, "a@example.org", True, False, "User A"),
        "tok_b": VerifiedSupabaseIdentity(uid2, "b@example.org", True, False, "User B"),
    }
    app_no_db, client_no_db, _ = patched_env(token_to_identity=tokens, db_configured=False)
    tc_no_db = _start_client(app_no_db, client_no_db, db_ok=False)
    try:
        r_db_503 = tc_no_db.get("/api/v1/users/me", headers={"Authorization": "Bearer tok_a"})
        assert r_db_503.status_code == 503
        _validate_contract(r_db_503.json(), "errors.schema.json")
    finally:
        tc_no_db.__exit__(None, None, None)

    # 3. Concurrent requests do not leak user identities across tasks
    app_conc, client_conc, _ = patched_env(token_to_identity=tokens)
    tc_conc = _start_client(app_conc, client_conc, db_ok=True)
    try:
        async def _concurrent_calls() -> tuple[httpx.Response, httpx.Response]:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app_conc),
                base_url="http://testserver",
            ) as ac:
                return await asyncio.gather(
                    ac.get("/api/v1/users/me", headers={"Authorization": "Bearer tok_a", "X-Request-ID": "req-a"}),
                    ac.get("/api/v1/users/me", headers={"Authorization": "Bearer tok_b", "X-Request-ID": "req-b"}),
                )

        ra, rb = asyncio.run(_concurrent_calls())
        assert ra.status_code == 200 and rb.status_code == 200
        assert ra.json()["data"]["user_id"] == str(uid1)
        assert rb.json()["data"]["user_id"] == str(uid2)
        assert ra.json()["meta"]["request_id"] == "req-a"
        assert rb.json()["meta"]["request_id"] == "req-b"
    finally:
        tc_conc.__exit__(None, None, None)


def test_lifespan_closes_supabase_auth_client_on_shutdown(monkeypatch: pytest.MonkeyPatch) -> None:
    close_calls = {"count": 0}
    orig_aclose = SupabaseAuthClient.aclose

    async def _tracked_aclose(self: SupabaseAuthClient) -> None:
        close_calls["count"] += 1
        await orig_aclose(self)

    monkeypatch.setattr(SupabaseAuthClient, "aclose", _tracked_aclose)
    settings = Settings(
        _env_file=None,
        SUPABASE_URL="https://demo-proj.supabase.co",
        SUPABASE_PUBLISHABLE_KEY="sb_pub_test_001",
    )
    app = create_app(settings=settings)
    with TestClient(app) as c:
        assert c.app.state.supabase_auth_client is not None
        assert c.app.state.supabase_auth_client.is_configured is True
    assert close_calls["count"] == 1
    assert app.state.supabase_auth_client is None
