"""Reusable FastAPI Bearer token extraction, identity resolution, and RBAC dependencies."""

from __future__ import annotations

import re
from collections.abc import Callable

from fastapi import Depends, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.exceptions import ErrorCode, ForbiddenError, ServiceUnavailableError, UnauthenticatedError
from app.integrations.supabase_auth import SupabaseAuthClient, VerifiedSupabaseIdentity
from app.models.enums import ProfileStatus, UserRole
from app.services.auth import AuthService, AuthenticatedUser

bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    description="Supabase Auth JWT access token passed as Authorization Bearer header.",
)

# Restrict token characters to standard JWT / URL-safe ASCII token alphabet (no whitespace/controls)
_VALID_TOKEN_RE = re.compile(r"^[A-Za-z0-9\-._~+/=]+$")


def extract_bearer_token(
    request: Request,
    _credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
) -> str:
    """Strictly parse a single Authorization Bearer header without trusting alternate headers."""
    auth_headers = request.headers.getlist("authorization")
    if not auth_headers:
        raise UnauthenticatedError("Authentication credentials are required.")
    if len(auth_headers) > 1:
        raise UnauthenticatedError("Duplicate Authorization headers are not permitted.")

    raw_value = auth_headers[0].strip()
    if not raw_value:
        raise UnauthenticatedError("Authentication credentials are required.")

    parts = raw_value.split(None, 1)
    scheme = parts[0]
    if scheme.lower() != "bearer":
        raise UnauthenticatedError("Unsupported authentication scheme; expected Bearer token.")

    if len(parts) < 2 or not parts[1].strip():
        raise UnauthenticatedError("Bearer authentication token is missing.")

    token = parts[1].strip()
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    if len(token) > settings.auth_max_token_length:
        raise UnauthenticatedError("Authentication token exceeds maximum permitted length.")

    if not _VALID_TOKEN_RE.fullmatch(token):
        raise UnauthenticatedError("Malformed Bearer authentication token.")

    return token


def _resolve_auth_service(request: Request) -> AuthService:
    auth_client: SupabaseAuthClient | None = getattr(
        request.app.state, "supabase_auth_client", None
    )
    if auth_client is None or not auth_client.is_configured:
        raise ServiceUnavailableError(
            "Authentication service is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )
    return AuthService(auth_client)


async def get_verified_identity(
    request: Request,
    token: str = Depends(extract_bearer_token),
) -> VerifiedSupabaseIdentity:
    """Verify the caller's Bearer token with Supabase Auth without touching the database."""
    auth_service = _resolve_auth_service(request)
    return await auth_service.verify_token(token)


async def get_current_user(
    request: Request,
    identity: VerifiedSupabaseIdentity = Depends(get_verified_identity),
) -> AuthenticatedUser:
    """Resolve or provision the authoritative database user profile for a verified identity.

    Suspended or invalid-role/status profiles are denied with 403 Forbidden.
    """
    session_factory = getattr(request.app.state, "db_sessionmaker", None)
    if session_factory is None:
        raise ServiceUnavailableError(
            "Database session is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )
    auth_service = _resolve_auth_service(request)
    from app.database.session import session_scope

    async with session_scope(session_factory) as db_session:
        return await auth_service.resolve_user_from_identity(identity, db_session)


async def get_current_active_user(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Require the authenticated application user to have active status."""
    if current_user.status == ProfileStatus.PENDING:
        raise ForbiddenError("Account activation is pending.")
    if current_user.status != ProfileStatus.ACTIVE:
        raise ForbiddenError("This account is not active.")
    return current_user


def require_roles(*allowed_roles: UserRole) -> Callable[..., AuthenticatedUser]:
    """Build an explicit deny-by-default role dependency requiring an active profile."""
    if not allowed_roles:
        raise ValueError("require_roles must declare at least one permitted UserRole.")
    allowed_set = frozenset(allowed_roles)

    async def _role_dependency(
        current_user: AuthenticatedUser = Depends(get_current_active_user),
    ) -> AuthenticatedUser:
        if current_user.role not in allowed_set:
            raise ForbiddenError("You do not have permission for this action.")
        return current_user

    return _role_dependency  # type: ignore[return-value]


require_citizen = require_roles(UserRole.CITIZEN)
require_emergency_responder = require_roles(UserRole.EMERGENCY_RESPONDER)
require_administrator = require_roles(UserRole.ADMINISTRATOR)
require_responder_or_administrator = require_roles(
    UserRole.EMERGENCY_RESPONDER,
    UserRole.ADMINISTRATOR,
)
