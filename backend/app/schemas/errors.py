"""Standardized error response schemas aligned with contracts/schemas/errors.schema.json."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.core.exceptions import ErrorCode
from app.schemas.common import ResponseMeta


class ErrorDetail(BaseModel):
    """Sanitized field-level error detail entry."""

    model_config = ConfigDict(extra="forbid")

    field: str | None = None
    code: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)


class ErrorBody(BaseModel):
    """Structured error body within ErrorResponse."""

    model_config = ConfigDict(extra="forbid")

    code: ErrorCode
    message: str = Field(..., min_length=1)
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """Uniform error response envelope across all /api/v1 endpoints."""

    model_config = ConfigDict(extra="forbid")

    error: ErrorBody
    meta: ResponseMeta
