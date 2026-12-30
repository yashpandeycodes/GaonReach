"""Tests for Request ID correlation, concurrency isolation, log sanitization, and CORS."""

from __future__ import annotations

import asyncio
import logging

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import LOGGER_NAME, request_id_ctx, sanitize_log_value
from app.main import create_app


def test_request_id_generated_and_matches_header_and_meta(client: TestClient) -> None:
    r1 = client.get("/api/v1/health")
    r2 = client.get("/api/v1/health")
    assert r1.status_code == 200
    assert r2.status_code == 200

    id1 = r1.headers["x-request-id"]
    id2 = r2.headers["x-request-id"]
    assert id1 != id2
    assert r1.json()["meta"]["request_id"] == id1
    assert r2.json()["meta"]["request_id"] == id2
    assert request_id_ctx.get() is None


def test_valid_incoming_request_id_propagates(client: TestClient) -> None:
    resp = client.get("/api/v1/health", headers={"X-Request-ID": "client-trace_01.ok"})
    assert resp.status_code == 200
    assert resp.headers["x-request-id"] == "client-trace_01.ok"
    assert resp.json()["meta"]["request_id"] == "client-trace_01.ok"


def test_invalid_or_oversized_request_id_is_replaced(client: TestClient) -> None:
    for bad_id in ("bad id with spaces", "x" * 100, "bad/slash"):
        resp = client.get("/api/v1/health", headers={"X-Request-ID": bad_id})
        assert resp.status_code == 200
        returned = resp.headers["x-request-id"]
        assert returned != bad_id
        assert returned.startswith("req-")
        assert resp.json()["meta"]["request_id"] == returned


def test_concurrent_requests_preserve_isolated_request_ids(
    test_settings: Settings,
) -> None:
    app = create_app(settings=test_settings)

    async def _run_concurrent() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
            tasks = [
                ac.get("/api/v1/health", headers={"X-Request-ID": f"concurrent-{idx}"})
                for idx in range(20)
            ]
            responses = await asyncio.gather(*tasks)

        for idx, resp in enumerate(responses):
            expected = f"concurrent-{idx}"
            assert resp.status_code == 200
            assert resp.headers["x-request-id"] == expected
            assert resp.json()["meta"]["request_id"] == expected

    asyncio.run(_run_concurrent())
    assert request_id_ctx.get() is None


def test_log_sanitization_prevents_multiline_injection(
    caplog: pytest.LogCaptureFixture,
    client: TestClient,
) -> None:
    assert sanitize_log_value("a\r\nb\nc\td") == "a b c d"
    logger = logging.getLogger(LOGGER_NAME)
    handler_count = len(logger.handlers)

    # Re-creating app must not attach duplicate stream handlers
    create_app(Settings(_env_file=None, app_env="test"))
    assert len(logger.handlers) == handler_count

    with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
        resp = client.get("/api/v1/health", headers={"X-Request-ID": "trace-log-1"})
        assert resp.status_code == 200
    assert any(getattr(rec, "request_id", None) == "trace-log-1" for rec in caplog.records)


def test_cors_allowed_disallowed_preflight_and_error_responses(
    test_settings: Settings,
) -> None:
    app: FastAPI = create_app(settings=test_settings)
    with TestClient(app) as c:
        allowed = c.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
        assert allowed.status_code == 200
        assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"
        assert "x-request-id" in allowed.headers.get("access-control-expose-headers", "").lower()

        disallowed = c.get("/api/v1/health", headers={"Origin": "https://evil.example.com"})
        assert disallowed.status_code == 200
        assert "access-control-allow-origin" not in disallowed.headers

        preflight = c.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "Authorization,Content-Type,X-Request-ID",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers.get("access-control-allow-origin") == "http://localhost:3000"

        err_cors = c.get(
            "/api/v1/does-not-exist",
            headers={"Origin": "http://localhost:3000", "X-Request-ID": "cors-err-1"},
        )
        assert err_cors.status_code == 404
        assert err_cors.headers.get("access-control-allow-origin") == "http://localhost:3000"
        assert err_cors.headers.get("x-request-id") == "cors-err-1"
