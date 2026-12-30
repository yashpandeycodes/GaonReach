"""Offline tests for SupabaseAuthClient HTTP token verification using httpx.MockTransport."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any

import httpx
import pytest

from app.core.config import Settings
from app.core.exceptions import AppError, ErrorCode, ServiceUnavailableError, UnauthenticatedError
from app.core.logging import LOGGER_NAME
from app.integrations.supabase_auth import SupabaseAuthClient


def _auth_settings(*, require_confirmed: bool = True) -> Settings:
    return Settings(
        _env_file=None,
        SUPABASE_URL="https://demo-proj.supabase.co",
        SUPABASE_PUBLISHABLE_KEY="sb_pub_test_key_001",
        AUTH_REQUEST_TIMEOUT=2.0,
        AUTH_REQUIRE_CONFIRMED_EMAIL=require_confirmed,
    )


def test_valid_token_verifies_identity_and_ignores_role_metadata() -> None:
    uid = uuid.UUID("2c8d8b74-3a91-4d49-8c3e-6b4e92b5f101")
    captured: dict[str, Any] = {}

    def _handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["method"] = request.method
        captured["headers"] = {k.lower(): v for k, v in request.headers.items()}
        return httpx.Response(
            200,
            json={
                "id": str(uid),
                "email": "asha@example.org",
                "email_confirmed_at": "2026-12-30T04:00:00Z",
                "is_anonymous": False,
                "role": "authenticated",
                "app_metadata": {"role": "administrator"},
                "user_metadata": {
                    "display_name": "Asha Devi",
                    "role": "administrator",
                    "is_admin": True,
                },
            },
        )

    async def _run() -> None:
        client = SupabaseAuthClient(_auth_settings(), transport=httpx.MockTransport(_handler))
        try:
            identity = await client.verify_access_token("jwt.header.sig")
            assert identity.user_id == uid
            assert identity.email == "asha@example.org"
            assert identity.email_confirmed is True
            assert identity.is_anonymous is False
            assert identity.display_name_candidate == "Asha Devi"
            assert not hasattr(identity, "role")
        finally:
            await client.aclose()

    asyncio.run(_run())
    assert captured["method"] == "GET"
    assert captured["url"] == "https://demo-proj.supabase.co/auth/v1/user"
    assert captured["headers"]["apikey"] == "sb_pub_test_key_001"
    assert captured["headers"]["authorization"] == "Bearer jwt.header.sig"


@pytest.mark.parametrize(
    ("status_code", "body", "expected_cls", "expected_http", "expected_code"),
    [
        (401, {"msg": "invalid JWT"}, UnauthenticatedError, 401, ErrorCode.UNAUTHENTICATED),
        (
            401,
            {"error_code": "bad_jwt", "msg": "token is expired: JWT expired"},
            UnauthenticatedError,
            401,
            ErrorCode.UNAUTHENTICATED,
        ),
        (403, {"msg": "session revoked"}, UnauthenticatedError, 401, ErrorCode.UNAUTHENTICATED),
        (
            401,
            {"message": "Invalid API key"},
            ServiceUnavailableError,
            503,
            ErrorCode.DATABASE_UNAVAILABLE,
        ),
        (429, {"msg": "too many requests"}, AppError, 429, ErrorCode.RATE_LIMITED),
        (502, {"msg": "bad gateway"}, ServiceUnavailableError, 503, ErrorCode.DATABASE_UNAVAILABLE),
        (302, {}, ServiceUnavailableError, 503, ErrorCode.DATABASE_UNAVAILABLE),
    ],
)
def test_upstream_status_error_mappings(
    status_code: int,
    body: dict[str, Any],
    expected_cls: type[AppError],
    expected_http: int,
    expected_code: ErrorCode,
) -> None:
    def _handler(_req: httpx.Request) -> httpx.Response:
        headers = {"Location": "https://evil.example.com"} if 300 <= status_code < 400 else {}
        return httpx.Response(status_code, json=body, headers=headers)

    async def _run() -> None:
        client = SupabaseAuthClient(_auth_settings(), transport=httpx.MockTransport(_handler))
        try:
            with pytest.raises(expected_cls) as exc_info:
                await client.verify_access_token("sample-secret-token")
            assert exc_info.value.status_code == expected_http
            assert exc_info.value.code == expected_code
            assert "sample-secret-token" not in exc_info.value.message
            assert "sb_pub_test_key_001" not in exc_info.value.message
        finally:
            await client.aclose()

    asyncio.run(_run())


@pytest.mark.parametrize(
    "payload",
    [
        "not-json",
        ["list-not-dict"],
        {"email": "asha@example.org", "email_confirmed_at": "2026-12-30T04:00:00Z"},
        {"id": "not-a-uuid", "email": "asha@example.org", "email_confirmed_at": "2026-12-30T04:00:00Z"},
    ],
)
def test_malformed_or_missing_uuid_upstream_payloads_return_503(payload: Any) -> None:
    def _handler(_req: httpx.Request) -> httpx.Response:
        if isinstance(payload, str):
            return httpx.Response(200, content=b"{not-valid-json")
        return httpx.Response(200, content=json.dumps(payload).encode("utf-8"))

    async def _run() -> None:
        client = SupabaseAuthClient(_auth_settings(), transport=httpx.MockTransport(_handler))
        try:
            with pytest.raises(ServiceUnavailableError) as exc_info:
                await client.verify_access_token("jwt.tok.en")
            assert exc_info.value.status_code == 503
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_rejects_anonymous_and_unconfirmed_email_identities() -> None:
    anon_payload = {
        "id": "2c8d8b74-3a91-4d49-8c3e-6b4e92b5f101",
        "is_anonymous": True,
        "role": "anon",
        "email": None,
    }
    unconfirmed_payload = {
        "id": "2c8d8b74-3a91-4d49-8c3e-6b4e92b5f101",
        "email": "pending@example.org",
        "is_anonymous": False,
        "email_confirmed_at": None,
        "confirmed_at": None,
    }

    phone_only_payload = {
        "id": "2c8d8b74-3a91-4d49-8c3e-6b4e92b5f101",
        "email": "phoneonly@example.org",
        "is_anonymous": False,
        "email_confirmed_at": None,
        "confirmed_at": "2026-12-30T04:00:00Z",
    }

    async def _run() -> None:
        for payload in (anon_payload, unconfirmed_payload, phone_only_payload):
            client = SupabaseAuthClient(
                _auth_settings(require_confirmed=True),
                transport=httpx.MockTransport(lambda _r, p=payload: httpx.Response(200, json=p)),
            )
            try:
                with pytest.raises(UnauthenticatedError):
                    await client.verify_access_token("jwt.tok.en")
            finally:
                await client.aclose()

    asyncio.run(_run())


def test_timeout_network_unconfigured_and_no_token_logging(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)
    secret_tok = "tok_must_never_appear_in_logs_999"

    async def _run() -> None:
        # Unconfigured
        unconf = SupabaseAuthClient(Settings(_env_file=None))
        assert unconf.is_configured is False
        with pytest.raises(ServiceUnavailableError):
            await unconf.verify_access_token(secret_tok)
        await unconf.aclose()

        # Timeout
        def _timeout_handler(req: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timed out", request=req)

        t_client = SupabaseAuthClient(_auth_settings(), transport=httpx.MockTransport(_timeout_handler))
        try:
            with pytest.raises(ServiceUnavailableError, match="timed out"):
                await t_client.verify_access_token(secret_tok)
        finally:
            await t_client.aclose()

        # Network error
        def _net_handler(req: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("dns fail", request=req)

        n_client = SupabaseAuthClient(_auth_settings(), transport=httpx.MockTransport(_net_handler))
        try:
            with pytest.raises(ServiceUnavailableError, match="temporarily unavailable"):
                await n_client.verify_access_token(secret_tok)
        finally:
            await n_client.aclose()
            assert n_client._client is None

    asyncio.run(_run())
    assert secret_tok not in caplog.text
    assert "sb_pub_test_key_001" not in caplog.text
