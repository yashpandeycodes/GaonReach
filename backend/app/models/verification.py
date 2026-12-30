"""Verification audit trail ORM model (append-only administrator decisions)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import (
    HumanVerificationStatus,
    VerificationDecision,
    enum_check_constraint,
)
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.profile import Profile
    from app.models.report import Report


class Verification(UUIDPrimaryKeyMixin, Base):
    """Append-only administrator verification decision log for a citizen report.

    Preserves historical audit trails (ON DELETE RESTRICT, no overwrites).
    Role enforcement (administrator only) is performed server-side in Phase 3/8.
    """

    __tablename__ = "verifications"
    __table_args__ = (
        enum_check_constraint("decision", VerificationDecision, constraint_name="valid_decision"),
        enum_check_constraint(
            "previous_verification_status",
            HumanVerificationStatus,
            constraint_name="valid_prev_status",
        ),
        enum_check_constraint(
            "new_verification_status",
            HumanVerificationStatus,
            constraint_name="valid_new_status",
        ),
        Index("ix_verifications_report_verified_at", "report_id", "verified_at"),
        Index("ix_verifications_reviewer_id", "reviewer_id"),
    )

    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reports.id", ondelete="RESTRICT"),
        nullable=False,
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("profiles.id", ondelete="RESTRICT"),
        nullable=False,
    )
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    previous_verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    is_closed_confirmed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_observation_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    report: Mapped[Report] = relationship("Report", back_populates="verifications", lazy="raise")
    reviewer: Mapped[Profile] = relationship("Profile", lazy="raise")
