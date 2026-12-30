"""Common Pydantic v2 response envelope and UTC metadata helpers."""

from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Generic, TypeVar

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field

from app.core.logging import request_id_ctx

T = TypeVar("T")


def utc_now() -> datetime:
    """Return timezone-aware current UTC timestamp."""
    return datetime.now(timezone.utc)


def format_utc_timestamp(dt: datetime | None = None) -> str:
    """Format a datetime as canonical ISO 8601 UTC string ending in 'Z'."""
    target = dt if dt is not None else utc_now()
    if target.tzinfo is None:
        target = target.replace(tzinfo=timezone.utc)
    else:
        target = target.astimezone(timezone.utc)
    return target.strftime("%Y-%m-%dT%H:%M:%SZ")


def resolve_request_id(request: Request | None = None) -> str:
    """Resolve the active request ID from request state or context var."""
    if request is not None:
        state_id = getattr(request.state, "request_id", None)
        if isinstance(state_id, str) and state_id:
            return state_id
    ctx_id = request_id_ctx.get()
    if ctx_id:
        return ctx_id
    return "req-untracked"


class ResponseMeta(BaseModel):
    """Standard metadata attached to every GaonReach API response."""

    model_config = ConfigDict(extra="forbid")

    request_id: str = Field(..., min_length=1, max_length=128)
    timestamp: str = Field(
        ...,
        pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$",
    )


def build_response_meta(request: Request | None = None) -> ResponseMeta:
    """Build standard ResponseMeta using the active request ID and current UTC time."""
    return ResponseMeta(
        request_id=resolve_request_id(request),
        timestamp=format_utc_timestamp(),
    )


class APIResponse(BaseModel, Generic[T]):
    """Standard success envelope wrapping typed payload and metadata."""

    model_config = ConfigDict(extra="forbid")

    data: T
    meta: ResponseMeta


class PaginationMeta(BaseModel):
    """Standard pagination metadata aligned with contracts/openapi.yaml."""

    model_config = ConfigDict(extra="forbid")

    page: int = Field(..., ge=1)
    page_size: int = Field(..., ge=1, le=100)
    total_items: int = Field(..., ge=0)
    total_pages: int = Field(..., ge=0)
    has_next: bool
    has_prev: bool


def build_pagination_meta(*, page: int, page_size: int, total_items: int) -> PaginationMeta:
    """Compute canonical pagination metadata deterministically."""
    total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
    return PaginationMeta(
        page=page,
        page_size=page_size,
        total_items=total_items,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_prev=page > 1 and total_pages > 0,
    )
