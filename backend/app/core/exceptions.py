"""Application exception hierarchy aligned with contracts/schemas/errors.schema.json."""

from __future__ import annotations

from enum import StrEnum
from typing import Any


class ErrorCode(StrEnum):
    """Canonical GaonReach API error codes from contracts/schemas/errors.schema.json."""

    VALIDATION_ERROR = "VALIDATION_ERROR"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    INVALID_STATE = "INVALID_STATE"
    UNSUPPORTED_MEDIA_TYPE = "UNSUPPORTED_MEDIA_TYPE"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    RATE_LIMITED = "RATE_LIMITED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    AI_SERVICE_UNAVAILABLE = "AI_SERVICE_UNAVAILABLE"
    ROUTING_SERVICE_UNAVAILABLE = "ROUTING_SERVICE_UNAVAILABLE"
    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class AppError(Exception):
    """Base application exception carrying canonical contract code and HTTP status."""

    def __init__(
        self,
        *,
        code: ErrorCode,
        message: str,
        status_code: int,
        details: list[dict[str, Any]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or []
        self.headers = headers


class BadRequestError(AppError):
    """Raised for invalid client input mapped to HTTP 400."""

    def __init__(
        self,
        message: str = "Invalid request.",
        *,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(
            code=ErrorCode.VALIDATION_ERROR,
            message=message,
            status_code=400,
            details=details,
        )


class UnauthenticatedError(AppError):
    """Raised when authentication credentials are missing or invalid (HTTP 401)."""

    def __init__(self, message: str = "Authentication credentials are required.") -> None:
        super().__init__(
            code=ErrorCode.UNAUTHENTICATED,
            message=message,
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )


class ForbiddenError(AppError):
    """Raised when an authenticated user lacks permission (HTTP 403)."""

    def __init__(self, message: str = "You do not have permission for this action.") -> None:
        super().__init__(
            code=ErrorCode.FORBIDDEN,
            message=message,
            status_code=403,
        )


class NotFoundError(AppError):
    """Raised when a requested resource cannot be found (HTTP 404)."""

    def __init__(self, message: str = "The requested resource was not found.") -> None:
        super().__init__(
            code=ErrorCode.NOT_FOUND,
            message=message,
            status_code=404,
        )


class ConflictError(AppError):
    """Raised on resource or workflow state conflicts (HTTP 409)."""

    def __init__(
        self,
        message: str = "The request conflicts with the current resource state.",
        *,
        code: ErrorCode = ErrorCode.CONFLICT,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=409,
        )


class ServiceUnavailableError(AppError):
    """Raised when a downstream dependency or module is unavailable (HTTP 503)."""

    def __init__(
        self,
        message: str = "The requested service is temporarily unavailable.",
        *,
        code: ErrorCode = ErrorCode.DATABASE_UNAVAILABLE,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=503,
        )
