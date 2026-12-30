"""Tests for centralized error handling and Phase 0B error-contract regression."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "contracts" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from app.core.config import Settings  # noqa: E402
from app.core.exceptions import ForbiddenError, NotFoundError, UnauthenticatedError  # noqa: E402
from app.main import create_app  # noqa: E402
from validate_contracts import validate_example_with_schema  # noqa: E402


def _assert_matches_error_schema(payload: dict) -> None:
    schemas, registry = _get_registry()
    validate_example_with_schema(
        payload, "errors.schema.json", None, schemas=schemas, registry=registry
    )


_REG_CACHE: tuple | None = None


def _get_registry() -> tuple:
    global _REG_CACHE
    if _REG_CACHE is None:
        from validate_contracts import load_schema_registry

        _REG_CACHE = load_schema_registry()
    return _REG_CACHE


def test_unknown_route_returns_standard_404(client: TestClient) -> None:
    resp = client.get("/api/v1/nonexistent", headers={"X-Request-ID": "err-404-test"})
    assert resp.status_code == 404
    body = resp.json()
    _assert_matches_error_schema(body)
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["meta"]["request_id"] == "err-404-test"
    assert resp.headers["x-request-id"] == "err-404-test"


def test_unsupported_method_returns_standard_405_with_allow_header(
    client: TestClient,
) -> None:
    resp = client.post("/api/v1/health", headers={"X-Request-ID": "err-405-test"})
    assert resp.status_code == 405
    assert "allow" in {k.lower() for k in resp.headers}
    body = resp.json()
    _assert_matches_error_schema(body)
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["meta"]["request_id"] == "err-405-test"


def test_test_only_routes_for_validation_domain_and_500_errors(
    test_settings: Settings,
) -> None:
    class _SampleBody(BaseModel):
        secret_token: str = Field(..., min_length=10)

    test_router = APIRouter()

    @test_router.post("/_test/validate")
    async def _validate_route(payload: _SampleBody) -> dict:
        return {"ok": True}

    @test_router.get("/_test/unauth")
    async def _unauth_route() -> None:
        raise UnauthenticatedError("Missing token.")

    @test_router.get("/_test/forbidden")
    async def _forbidden_route() -> None:
        raise ForbiddenError()

    @test_router.get("/_test/notfound")
    async def _notfound_route() -> None:
        raise NotFoundError("Segment R-999 not found.")

    @test_router.get("/_test/boom")
    async def _boom_route() -> None:
        raise RuntimeError("sensitive internal db password leaked here")

    app = create_app(settings=test_settings)
    app.include_router(test_router)

    with TestClient(app, raise_server_exceptions=False) as c:
        # 422 validation error sanitizes sensitive input values
        v_resp = c.post(
            "/_test/validate",
            json={"secret_token": "raw-pwd"},
            headers={"X-Request-ID": "err-422-test"},
        )
        assert v_resp.status_code == 422
        v_body = v_resp.json()
        _assert_matches_error_schema(v_body)
        assert v_body["error"]["code"] == "VALIDATION_ERROR"
        assert "raw-pwd" not in v_resp.text
        assert v_body["meta"]["request_id"] == "err-422-test"

        # 401 preserves WWW-Authenticate header
        u_resp = c.get("/_test/unauth")
        assert u_resp.status_code == 401
        assert u_resp.headers.get("www-authenticate") == "Bearer"
        _assert_matches_error_schema(u_resp.json())
        assert u_resp.json()["error"]["code"] == "UNAUTHENTICATED"

        # 403 & 404 domain errors
        f_resp = c.get("/_test/forbidden")
        assert f_resp.status_code == 403
        _assert_matches_error_schema(f_resp.json())
        assert f_resp.json()["error"]["code"] == "FORBIDDEN"

        n_resp = c.get("/_test/notfound")
        assert n_resp.status_code == 404
        _assert_matches_error_schema(n_resp.json())
        assert n_resp.json()["error"]["code"] == "NOT_FOUND"

        # 500 unexpected exception preserves X-Request-ID, CORS, and omits traceback/message
        b_resp = c.get(
            "/_test/boom",
            headers={"Origin": "http://localhost:3000", "X-Request-ID": "err-500-test"},
        )
        assert b_resp.status_code == 500
        b_body = b_resp.json()
        _assert_matches_error_schema(b_body)
        assert b_body["error"]["code"] == "INTERNAL_ERROR"
        assert b_body["meta"]["request_id"] == "err-500-test"
        assert b_resp.headers.get("x-request-id") == "err-500-test"
        assert b_resp.headers.get("access-control-allow-origin") == "http://localhost:3000"
        assert "Traceback" not in b_resp.text
        assert "sensitive internal db password" not in b_resp.text
