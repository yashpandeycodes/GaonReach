"""AIAnalysis ORM model persisting provisional Member 3 inference records."""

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
    Integer,
    String,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import (
    AIAnalysisStatus,
    AIAnalysisType,
    DataProvenance,
    enum_check_constraint,
)
from app.models.mixins import CreatedAtMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.report import Report
    from app.models.report_media import ReportMedia


class AIAnalysis(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Structured AI vision/voice/passability output linked to a report and optional media."""

    __tablename__ = "ai_analyses"
    __table_args__ = (
        ForeignKeyConstraint(
            ["report_id", "media_id"],
            ["report_media.report_id", "report_media.id"],
            name="fk_ai_analyses_report_media_match",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0)",
            name="confidence_range",
        ),
        CheckConstraint(
            "processing_duration_ms IS NULL OR processing_duration_ms >= 0",
            name="nonneg_duration",
        ),
        CheckConstraint(
            "requires_human_verification IS TRUE",
            name="requires_human_verification",
        ),
        CheckConstraint("provenance = 'ai_inferred'", name="ai_inferred_provenance"),
        enum_check_constraint("analysis_type", AIAnalysisType, constraint_name="valid_type"),
        enum_check_constraint("status", AIAnalysisStatus, constraint_name="valid_status"),
        enum_check_constraint("provenance", DataProvenance, constraint_name="valid_provenance"),
        Index("ix_ai_analyses_report_id", "report_id"),
        Index("ix_ai_analyses_status", "status"),
    )

    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reports.id", ondelete="RESTRICT"),
        nullable=False,
    )
    media_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    analysis_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=AIAnalysisStatus.PENDING.value
    )
    structured_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    provenance: Mapped[str] = mapped_column(
        String(32), nullable=False, default=DataProvenance.AI_INFERRED.value
    )
    requires_human_verification: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    model_provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    processing_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    failure_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    report: Mapped[Report] = relationship("Report", back_populates="ai_analyses", lazy="raise")
    media: Mapped[ReportMedia | None] = relationship(
        "ReportMedia",
        primaryjoin="and_(AIAnalysis.report_id == ReportMedia.report_id, AIAnalysis.media_id == ReportMedia.id)",
        foreign_keys="[AIAnalysis.report_id, AIAnalysis.media_id]",
        viewonly=True,
        lazy="raise",
    )
