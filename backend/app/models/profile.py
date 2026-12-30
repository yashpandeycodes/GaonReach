"""User profile ORM model linked to Supabase Auth user UUIDs."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import ProfileStatus, UserRole, enum_check_constraint
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.village import Village


class Profile(TimestampMixin, Base):
    """Application user profile keyed by Supabase auth.users.id UUID.

    External FK note:
        The external Supabase-managed ``auth.users(id)`` table is NOT declared
        in Base.metadata so offline DDL compilation stays self-contained.
        The cross-schema FK (profiles.id -> auth.users.id ON DELETE RESTRICT)
        will be added explicitly in a reviewed Phase 2D Alembic migration.
    """

    __tablename__ = "profiles"
    __table_args__ = (
        enum_check_constraint("role", UserRole, constraint_name="valid_role"),
        enum_check_constraint("status", ProfileStatus, constraint_name="valid_status"),
        Index("ix_profiles_village_id", "village_id"),
        Index("ix_profiles_role", "role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=UserRole.CITIZEN.value,
        server_default=UserRole.CITIZEN.value,
    )
    village_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("villages.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ProfileStatus.ACTIVE.value,
        server_default=ProfileStatus.ACTIVE.value,
    )
    preferred_language: Mapped[str | None] = mapped_column(String(16), nullable=True)

    village: Mapped[Village | None] = relationship(
        "Village",
        back_populates="profiles",
        lazy="raise",
    )
