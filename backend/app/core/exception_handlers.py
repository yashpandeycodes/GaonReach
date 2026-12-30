"""Centralized exception handlers and ASGI fallback aligned with errors.schema.json."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.exceptions import AppError, ErrorCode
from app.core.logging import LOGGER_NAME, sanitize_log_value
from app.schemas.common import build_response_meta
from app.schemas.errors import ErrorBody, ErrorDetail, ErrorResponse

logger = logging.getLogger(LOGGER_NAME)

_STATUS_TO_ERROR_CODE: dict[int, ErrorCode] = {
    400: ErrorCode.VALIDATION_ERROR,
    401: ErrorCode.UNAUTHENTICATED,
    403: ErrorCode.FORBIDDEN,
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.VALIDATION_ERROR,
    409: ErrorCode.CONFLICT,
    413: ErrorCode.FILE_TOO_LARGE,
    415: ErrorCode.UNSUPPORTED_MEDIA_TYPE,
    422: ErrorCode.VALIDATION_ERROR,
    429: ErrorCode.RATE_LIMITED,
    503: ErrorCode.DATABASE_UNAVAILABLE,
}

_SAFE_STATUS_MESSAGES: dict[int, str] = {
    400: "Invalid request.",
    401: "Authentication credentials are required.",
    403: "You do not have permission for this action.",
    404: "The requested resource was not found.",
    405: "Method not allowed for this endpoint.",
    409: "The request conflicts with the current resource state.",
    413: "Uploaded file exceeds maximum allowed size.",
    415: "Unsupported media type.",
    422: "Request validation failed.",
    429: "Rate limit exceeded.",
    503: "Service temporarily unavailable.",
}


def build_error_json_response(
    request: Request | None,
    *,
    status_code: int,
    code: ErrorCode,
    message: str,
    details: list[ErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Serialize a contract-compliant ErrorResponse JSON payload."""
    payload = ErrorResponse(
        error=ErrorBody(
            code=code,
            message=message,
            details=details or [],
        ),
        meta=build_response_meta(request),
    )
    return JSONResponse(
        status_code=status_code,
        content=payload.model_dump(),
        headers=headers,
    )


def _sanitize_validation_errors(raw_errors: Any) -> list[ErrorDetail]:
    """Extract safe field, code, and message tuples without echoing raw inputs."""
    sanitized: list[ErrorDetail] = []
    for err in raw_errors:
        loc = err.get("loc") or ()
        field_parts = [str(part) for part in loc]
        field_name = ".".join(field_parts) if field_parts else None
        err_code = sanitize_log_value(err.get("type", "validation_error"), max_length=64)
        err_msg = sanitize_log_value(err.get("msg", "Invalid value."), max_length=256)
        sanitized.append(
            ErrorDetail(
                field=field_name,
                code=err_code or "validation_error",
                message=err_msg or "Invalid value.",
            )
        )
    return sanitized


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """Handle domain AppError exceptions with canonical envelope."""
    details = [
        ErrorDetail(
            field=d.get("field"),
            code=str(d.get("code", exc.code.value)),
            message=str(d.get("message", exc.message)),
        )
        for d in exc.details
    ]
    return build_error_json_response(
        request,
        status_code=exc.status_code,
        code=exc.code,
        message=exc.message,
        details=details,
        headers=exc.headers,
    )


async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    """Handle Starlette/FastAPI HTTPException using canonical ErrorResponse."""
    status_code = exc.status_code
    if status_code >= 500:
        code = _STATUS_TO_ERROR_CODE.get(status_code, ErrorCode.INTERNAL_ERROR)
        message = _SAFE_STATUS_MESSAGES.get(
            status_code, "An unexpected internal server error occurred."
        )
    else:
        code = _STATUS_TO_ERROR_CODE.get(status_code, ErrorCode.VALIDATION_ERROR)
        if status_code == 405:
            message = _SAFE_STATUS_MESSAGES[405]
        elif isinstance(exc.detail, str) and exc.detail.strip() and status_code != 404:
            message = sanitize_log_value(exc.detail, max_length=256)
        else:
            message = _SAFE_STATUS_MESSAGES.get(status_code, "Request failed.")

    headers = dict(exc.headers) if exc.headers else None
    return build_error_json_response(
        request,
        status_code=status_code,
        code=code,
        message=message,
        details=[],
        headers=headers,
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Handle Pydantic/FastAPI RequestValidationError with sanitized details."""
    return build_error_json_response(
        request,
        status_code=422,
        code=ErrorCode.VALIDATION_ERROR,
        message="Request validation failed for one or more fields.",
        details=_sanitize_validation_errors(exc.errors()),
    )


async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Handle unexpected exceptions without leaking tracebacks or secrets."""
    logger.error(
        "Unhandled server exception: %s",
        type(exc).__name__,
        extra={
            "method": request.method,
            "path": sanitize_log_value(request.url.path, max_length=256),
            "status_code": 500,
            "event": "unhandled_exception",
        },
    )
    return build_error_json_response(
        request,
        status_code=500,
        code=ErrorCode.INTERNAL_ERROR,
        message="An unexpected internal server error occurred.",
        details=[],
    )


class UnhandledExceptionMiddleware:
    """Inner ASGI guard catching unexpected exceptions before exiting CORS/RequestId layers."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def _tracking_send(message: dict[str, Any]) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, _tracking_send)
        except Exception as exc:
            if response_started:
                raise
            request = Request(scope, receive=receive)
            response = await unhandled_exception_handler(request, exc)
            await response(scope, receive, send)


def register_exception_handlers(app: FastAPI) -> None:
    """Register all standardized exception handlers on the FastAPI instance."""
    app.add_exception_handler(AppError, app_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)
