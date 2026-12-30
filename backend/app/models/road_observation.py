"""Time-sensitive RoadObservation ORM model keeping provenance and verification separate."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import (
    DataProvenance,
    HumanVerificationStatus,
    ObservationSourceType,
    RoadCondition,
    SeverityLevel,
    enum_check_constraint,
)
from app.models.mixins import CreatedAtMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.report import Report
    from app.models.road_segment import RoadSegment
    from app.models.village import Village


class RoadObservation(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Time-stamped road condition observation separated from permanent road geometry.

    Preserves source provenance, verification status, condition, and observed_at
    timestamps as distinct columns so stale observations keep prior verification
    history and disputed observations can coexist.
    """

    __tablename__ = "road_observations"
    __table_args__ = (
        UniqueConstraint(
            "village_id", "observation_code", name="uq_road_observations_village_code"
        ),
        ForeignKeyConstraint(
            ["village_id", "segment_id"],
            ["road_segments.village_id", "road_segments.id"],
            name="fk_observations_segment_village",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["village_id", "report_id"],
            ["reports.village_id", "reports.id"],
            name="fk_observations_report_village",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0)",
            name="confidence_range",
        ),
        enum_check_constraint(
            "source_type", ObservationSourceType, constraint_name="valid_source_type"
        ),
        enum_check_constraint("condition", RoadCondition, constraint_name="valid_condition"),
        enum_check_constraint("severity", SeverityLevel, constraint_name="valid_severity"),
        enum_check_constraint("provenance", DataProvenance, constraint_name="valid_provenance"),
        enum_check_constraint(
            "verification_status",
            HumanVerificationStatus,
            constraint_name="valid_verification_status",
        ),
        Index(
            "ix_road_observations_seg_observed_at",
            "segment_id",
            "observed_at",
        ),
        Index(
            "ix_road_observations_village_verif",
            "village_id",
            "verification_status",
        ),
    )

    observation_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    village_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("villages.id", ondelete="RESTRICT"),
        nullable=False,
    )
    segment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    report_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    source_type: Mapped[str] = mapped_column(String(48), nullable=False)
    condition: Mapped[str] = mapped_column(
        String(32), nullable=False, default=RoadCondition.UNKNOWN.value
    )
    severity: Mapped[str] = mapped_column(
        String(24), nullable=False, default=SeverityLevel.UNKNOWN.value
    )
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=HumanVerificationStatus.UNVERIFIED.value
    )
    provenance: Mapped[str] = mapped_column(
        String(32), nullable=False, default=DataProvenance.OBSERVED.value
    )
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    evidence_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    village: Mapped[Village] = relationship("Village", lazy="raise")
    segment: Mapped[RoadSegment] = relationship(
        "RoadSegment",
        primaryjoin="and_(RoadObservation.village_id == RoadSegment.village_id, RoadObservation.segment_id == RoadSegment.id)",
        foreign_keys="[RoadObservation.village_id, RoadObservation.segment_id]",
        viewonly=True,
        lazy="raise",
    )
    report: Mapped[Report | None] = relationship(
        "Report",
        primaryjoin="and_(RoadObservation.village_id == Report.village_id, RoadObservation.report_id == Report.id)",
        foreign_keys="[RoadObservation.village_id, RoadObservation.report_id]",
        viewonly=True,
        lazy="raise",
    )
