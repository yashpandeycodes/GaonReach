"""Pure ASGI Request-ID correlation and safe HTTP access logging middleware."""

from __future__ import annotations

import logging
import re
import time
import uuid
from typing import Any

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.logging import LOGGER_NAME, request_id_ctx, sanitize_log_value

logger = logging.getLogger(LOGGER_NAME)

REQUEST_ID_HEADER = b"x-request-id"
_VALID_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def generate_request_id() -> str:
    """Generate a compact, URL/header-safe request correlation ID."""
    return f"req-{uuid.uuid4().hex[:16]}"


def resolve_incoming_request_id(headers: list[tuple[bytes, bytes]]) -> str:
    """Accept valid client X-Request-ID values or replace malformed/oversized IDs."""
    for name, value in headers:
        if name.lower() == REQUEST_ID_HEADER:
            try:
                candidate = value.decode("ascii").strip()
            except UnicodeDecodeError:
                return generate_request_id()
            if _VALID_REQUEST_ID_RE.fullmatch(candidate):
                return candidate
            return generate_request_id()
    return generate_request_id()


class RequestIdMiddleware:
    """Assigns a request-scoped correlation ID and logs sanitized request metrics."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = list(scope.get("headers", []))
        request_id = resolve_incoming_request_id(headers)

        state = scope.setdefault("state", {})
        state["request_id"] = request_id
        token = request_id_ctx.set(request_id)

        start = time.perf_counter()
        status_code = 500

        async def _send_with_request_id(message: dict[str, Any]) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message.get("status", 500))
                filtered_headers = [
                    (k, v)
                    for k, v in message.get("headers", [])
                    if k.lower() != REQUEST_ID_HEADER
                ]
                filtered_headers.append((REQUEST_ID_HEADER, request_id.encode("ascii")))
                message["headers"] = filtered_headers
            await send(message)

        try:
            await self.app(scope, receive, _send_with_request_id)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
            method = sanitize_log_value(scope.get("method", "UNKNOWN"), max_length=16)
            path = sanitize_log_value(scope.get("path", "/"), max_length=256)
            logger.info(
                "HTTP request completed",
                extra={
                    "request_id": request_id,
                    "method": method,
                    "path": path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                    "event": "http_request",
                },
            )
            request_id_ctx.reset(token)
