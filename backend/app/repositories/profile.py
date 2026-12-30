"""Async SQLAlchemy repository for user profile lookup and concurrent-safe provisioning."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ErrorCode, ServiceUnavailableError
from app.core.logging import LOGGER_NAME
from app.models.enums import ProfileStatus, UserRole
from app.models.profile import Profile
from app.models.village import Village

logger = logging.getLogger(LOGGER_NAME)


@dataclass(frozen=True, slots=True)
class ProfileRecord:
    """Authoritative database profile combined with resolved external village code."""

    id: uuid.UUID
    display_name: str
    role: str
    status: str
    village_id: uuid.UUID | None
    village_code: str | None
    preferred_language: str | None
    created_at: datetime
    updated_at: datetime


class ProfileRepository:
    """Data-access layer for application profiles keyed by Supabase auth.users.id."""

    async def get_by_id_with_village(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
    ) -> ProfileRecord | None:
        """Fetch an application profile plus optional village_code in one SQL query."""
        stmt = (
            select(Profile, Village.village_code)
            .outerjoin(Village, Profile.village_id == Village.id)
            .where(Profile.id == user_id)
        )
        try:
            row = (await session.execute(stmt)).first()
        except SQLAlchemyError as exc:
            logger.error(
                "Database error while retrieving user profile",
                extra={"event": "profile_lookup_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while retrieving user profile.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None

        if row is None:
            return None

        profile, village_code = row
        return ProfileRecord(
            id=profile.id,
            display_name=profile.display_name,
            role=profile.role,
            status=profile.status,
            village_id=profile.village_id,
            village_code=village_code,
            preferred_language=profile.preferred_language,
            created_at=profile.created_at,
            updated_at=profile.updated_at,
        )

    async def provision_citizen_if_missing(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        display_name: str,
        preferred_language: str | None = None,
    ) -> tuple[ProfileRecord, bool]:
        """Atomically insert a default citizen profile on first login without overwriting existing rows.

        Uses PostgreSQL INSERT ... ON CONFLICT (id) DO NOTHING RETURNING id followed by an
        authoritative SELECT so concurrent first-login requests cannot create duplicates or
        overwrite pre-existing administrator, responder, or suspended profiles.
        """
        insert_stmt = (
            postgresql.insert(Profile)
            .values(
                id=user_id,
                display_name=display_name,
                role=UserRole.CITIZEN.value,
                status=ProfileStatus.ACTIVE.value,
                village_id=None,
                preferred_language=preferred_language,
            )
            .on_conflict_do_nothing(index_elements=[Profile.id])
            .returning(Profile.id)
        )

        try:
            inserted_id = (await session.execute(insert_stmt)).scalar_one_or_none()
            if inserted_id is not None:
                await session.commit()
                created = True
            else:
                await session.rollback()
                created = False
        except IntegrityError as exc:
            await session.rollback()
            logger.error(
                "Database integrity constraint failure during profile provisioning",
                extra={"event": "profile_provision_integrity_error", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database constraint prevented user profile provisioning.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None
        except SQLAlchemyError as exc:
            await session.rollback()
            logger.error(
                "Database error during profile provisioning",
                extra={"event": "profile_provision_failed", "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                "Database error while provisioning user profile.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            ) from None

        record = await self.get_by_id_with_village(session, user_id)
        if record is None:
            logger.error(
                "Authoritative profile lookup returned missing row after provisioning attempt",
                extra={"event": "profile_lookup_after_provision_missing"},
            )
            raise ServiceUnavailableError(
                "Failed to resolve user profile after provisioning.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )
        return record, created
