"""Authenticated user identity endpoints aligned with contracts/openapi.yaml."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from app.api.dependencies.auth import get_current_user
from app.schemas.auth import CurrentUserPayload, CurrentUserResponse
from app.schemas.common import build_response_meta, format_utc_timestamp
from app.schemas.errors import ErrorResponse
from app.services.auth import AuthenticatedUser

router = APIRouter(tags=["Auth"])


@router.get(
    "/users/me",
    operation_id="getCurrentUser",
    summary="Get current authenticated user profile",
    description=(
        "Return server-resolved user identity, authorized role, account status, and "
        "external village identifier from a verified Supabase Auth Bearer token."
    ),
    response_model=CurrentUserResponse,
    responses={
        401: {
            "description": "Missing, expired, or invalid Supabase Bearer token.",
            "model": ErrorResponse,
        },
        403: {
            "description": "Authenticated account is suspended or unauthorized.",
            "model": ErrorResponse,
        },
        429: {
            "description": "Authentication verification rate limit exceeded.",
            "model": ErrorResponse,
        },
        503: {
            "description": "Authentication or database service unavailable.",
            "model": ErrorResponse,
        },
    },
)
async def get_users_me(
    request: Request,
    response: Response,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> CurrentUserResponse:
    """Return the authenticated caller's server-resolved application profile."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    payload = CurrentUserPayload(
        user_id=current_user.user_id,
        display_name=current_user.display_name,
        role=current_user.role,
        village_id=current_user.village_code,
        status=current_user.status,
        created_at=format_utc_timestamp(current_user.created_at),
    )
    return CurrentUserResponse(
        data=payload,
        meta=build_response_meta(request),
    )
