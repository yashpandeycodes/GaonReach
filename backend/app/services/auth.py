"""Authentication orchestration, safe citizen provisioning, and account validation."""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.exceptions import ErrorCode, ForbiddenError, ServiceUnavailableError
from app.core.logging import LOGGER_NAME
from app.database.session import session_scope
from app.integrations.supabase_auth import SupabaseAuthClient, VerifiedSupabaseIdentity
from app.models.enums import ProfileStatus, UserRole
from app.repositories.profile import ProfileRecord, ProfileRepository

logger = logging.getLogger(LOGGER_NAME)

DEFAULT_DISPLAY_NAME = "Community Member"
MAX_DISPLAY_NAME_LENGTH = 120
_CONTROL_CHAR_RE = re.compile(r"[\r\n\t\x00-\x1f\x7f]+")


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """Authoritative server-resolved application user context."""

    user_id: uuid.UUID
    email: str
    display_name: str
    role: UserRole
    status: ProfileStatus
    village_id: uuid.UUID | None
    village_code: str | None
    preferred_language: str | None
    created_at: datetime


def normalize_display_name(candidate: str | None) -> str:
    """Sanitize untrusted provider display-name metadata into a safe 1..120 char label.

    Never emits email addresses, control characters, or empty strings.
    """
    if not isinstance(candidate, str):
        return DEFAULT_DISPLAY_NAME

    cleaned = _CONTROL_CHAR_RE.sub(" ", candidate)
    cleaned = " ".join(cleaned.split()).strip()
    if not cleaned:
        return DEFAULT_DISPLAY_NAME
    if "@" in cleaned:
        return DEFAULT_DISPLAY_NAME
    if len(cleaned) > MAX_DISPLAY_NAME_LENGTH:
        cleaned = cleaned[:MAX_DISPLAY_NAME_LENGTH].rstrip()
    return cleaned or DEFAULT_DISPLAY_NAME


def _validate_authoritative_profile(
    record: ProfileRecord,
    *,
    identity: VerifiedSupabaseIdentity,
) -> AuthenticatedUser:
    """Validate database role & status strictly (fail-closed) and reject suspended users."""
    try:
        role = UserRole(record.role)
    except ValueError:
        logger.warning(
            "User profile holds unrecognized role; denying access",
            extra={"event": "auth_unknown_role"},
        )
        raise ForbiddenError("Account role is not authorized.") from None

    try:
        status = ProfileStatus(record.status)
    except ValueError:
        logger.warning(
            "User profile holds unrecognized status; denying access",
            extra={"event": "auth_unknown_status"},
        )
        raise ForbiddenError("Account status is not authorized.") from None

    if status == ProfileStatus.SUSPENDED:
        raise ForbiddenError("This account has been suspended.")

    return AuthenticatedUser(
        user_id=record.id,
        email=identity.email,
        display_name=record.display_name,
        role=role,
        status=status,
        village_id=record.village_id,
        village_code=record.village_code,
        preferred_language=record.preferred_language,
        created_at=record.created_at,
    )


class AuthService:
    """Coordinates external Supabase verification with database profile resolution."""

    def __init__(
        self,
        auth_client: SupabaseAuthClient,
        profile_repository: ProfileRepository | None = None,
    ) -> None:
        self._auth_client = auth_client
        self._profile_repo = profile_repository or ProfileRepository()

    async def verify_token(self, token: str) -> VerifiedSupabaseIdentity:
        """Verify access token via Supabase Auth without holding a database connection."""
        return await self._auth_client.verify_access_token(token)

    async def resolve_user_from_identity(
        self,
        identity: VerifiedSupabaseIdentity,
        session: AsyncSession,
    ) -> AuthenticatedUser:
        """Load existing profile or atomically provision a citizen profile for identity."""
        record = await self._profile_repo.get_by_id_with_village(session, identity.user_id)
        if record is None:
            safe_name = normalize_display_name(identity.display_name_candidate)
            record, created = await self._profile_repo.provision_citizen_if_missing(
                session,
                user_id=identity.user_id,
                display_name=safe_name,
                preferred_language=identity.preferred_language_hint,
            )
            if created:
                logger.info(
                    "Provisioned initial citizen profile for verified Supabase account",
                    extra={"event": "profile_provisioned", "role": UserRole.CITIZEN.value},
                )
        return _validate_authoritative_profile(record, identity=identity)

    async def authenticate_token(
        self,
        token: str,
        *,
        session: AsyncSession | None = None,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
    ) -> AuthenticatedUser:
        """Verify token remotely first, then open/use DB session only for profile resolution."""
        identity = await self.verify_token(token)

        if session is not None:
            return await self.resolve_user_from_identity(identity, session)

        if session_factory is None:
            raise ServiceUnavailableError(
                "Database session is not configured.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )

        async with session_scope(session_factory) as db_session:
            return await self.resolve_user_from_identity(identity, db_session)
