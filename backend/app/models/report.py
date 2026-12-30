"""Citizen Road Report ORM model with independent AI and verification states."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import (
    AIAnalysisStatus,
    HumanVerificationStatus,
    ReportWorkflowStatus,
    RoadCondition,
    enum_check_constraint,
)
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.ai_analysis import AIAnalysis
    from app.models.landmark import Landmark
    from app.models.profile import Profile
    from app.models.report_media import ReportMedia
    from app.models.road_segment import RoadSegment
    from app.models.verification import Verification
    from app.models.village import Village


class Report(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Citizen road-condition submission persisted independently of AI processing."""

    __tablename__ = "reports"
    __table_args__ = (
        UniqueConstraint("village_id", "id", name="uq_reports_village_id_id"),
        ForeignKeyConstraint(
            ["village_id", "segment_id"],
            ["road_segments.village_id", "road_segments.id"],
            name="fk_reports_segment_village",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["village_id", "landmark_id"],
            ["landmarks.village_id", "landmarks.id"],
            name="fk_reports_landmark_village",
            ondelete="RESTRICT",
        ),
        enum_check_constraint("issue_category", RoadCondition, constraint_name="valid_issue_cat"),
        enum_check_constraint(
            "workflow_status", ReportWorkflowStatus, constraint_name="valid_workflow_status"
        ),
        enum_check_constraint(
            "ai_analysis_status", AIAnalysisStatus, constraint_name="valid_ai_status"
        ),
        enum_check_constraint(
            "verification_status",
            HumanVerificationStatus,
            constraint_name="valid_verification_status",
        ),
        Index("ix_reports_reporter_created", "reporter_id", "created_at"),
        Index(
            "ix_reports_village_workflow",
            "village_id",
            "workflow_status",
            "verification_status",
        ),
    )

    reporter_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("profiles.id", ondelete="RESTRICT"),
        nullable=False,
    )
    village_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("villages.id", ondelete="RESTRICT"),
        nullable=False,
    )
    segment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    landmark_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    gps_geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=True),
        nullable=False,
    )
    issue_category: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    landmark_text: Mapped[str | None] = mapped_column(String(200), nullable=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    workflow_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ReportWorkflowStatus.SUBMITTED.value,
    )
    ai_analysis_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=AIAnalysisStatus.NOT_REQUESTED.value,
    )
    verification_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=HumanVerificationStatus.COMMUNITY_REPORTED.value,
    )

    reporter: Mapped[Profile] = relationship("Profile", lazy="raise")
    village: Mapped[Village] = relationship("Village", lazy="raise")
    segment: Mapped[RoadSegment | None] = relationship(
        "RoadSegment",
        primaryjoin="and_(Report.village_id == RoadSegment.village_id, Report.segment_id == RoadSegment.id)",
        foreign_keys="[Report.village_id, Report.segment_id]",
        viewonly=True,
        lazy="raise",
    )
    landmark: Mapped[Landmark | None] = relationship(
        "Landmark",
        primaryjoin="and_(Report.village_id == Landmark.village_id, Report.landmark_id == Landmark.id)",
        foreign_keys="[Report.village_id, Report.landmark_id]",
        viewonly=True,
        lazy="raise",
    )
    media_items: Mapped[list[ReportMedia]] = relationship(
        "ReportMedia",
        primaryjoin="and_(Report.village_id == ReportMedia.village_id, Report.id == ReportMedia.report_id)",
        foreign_keys="[ReportMedia.village_id, ReportMedia.report_id]",
        viewonly=True,
        lazy="raise",
    )
    ai_analyses: Mapped[list[AIAnalysis]] = relationship(
        "AIAnalysis",
        back_populates="report",
        lazy="raise",
    )
    verifications: Mapped[list[Verification]] = relationship(
        "Verification",
        back_populates="report",
        lazy="raise",
    )
