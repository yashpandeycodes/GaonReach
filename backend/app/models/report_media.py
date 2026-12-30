"""ReportMedia ORM model supporting two-step upload, ownership, and orphan cleanup."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import MediaAttachmentStatus, MediaKind, enum_check_constraint
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.profile import Profile
    from app.models.village import Village


class ReportMedia(UUIDPrimaryKeyMixin, Base):
    """Metadata for citizen-uploaded road photos/voice clips stored in Supabase Storage.

    Never stores raw binary payloads or permanent public/signed URLs.
    Internal storage_bucket/storage_object_path stay server-side only.
    Service layer enforces uploader ownership (uploaded_by == current_user.id)
    when attaching media to a report in POST /api/v1/reports.
    """

    __tablename__ = "report_media"
    __table_args__ = (
        UniqueConstraint(
            "storage_bucket", "storage_object_path", name="uq_report_media_storage_object"
        ),
        UniqueConstraint("report_id", "id", name="uq_report_media_report_id_id"),
        ForeignKeyConstraint(
            ["village_id", "report_id"],
            ["reports.village_id", "reports.id"],
            name="fk_report_media_report_village",
            ondelete="RESTRICT",
        ),
        CheckConstraint("size_bytes > 0 AND size_bytes <= 10485760", name="valid_size_bytes"),
        CheckConstraint(
            "("
            "(attachment_status = 'unattached' AND report_id IS NULL AND attached_at IS NULL)"
            " OR "
            "(attachment_status = 'attached' AND report_id IS NOT NULL AND attached_at IS NOT NULL)"
            " OR "
            "(attachment_status = 'expired' AND report_id IS NULL)"
            ")",
            name="valid_attachment_lifecycle",
        ),
        enum_check_constraint("media_type", MediaKind, constraint_name="valid_media_type"),
        enum_check_constraint(
            "attachment_status",
            MediaAttachmentStatus,
            constraint_name="valid_attachment_status",
        ),
        Index("ix_report_media_uploader_status", "uploaded_by", "attachment_status"),
        Index("ix_report_media_status_expires", "attachment_status", "expires_at"),
    )

    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("profiles.id", ondelete="RESTRICT"),
        nullable=False,
    )
    village_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("villages.id", ondelete="RESTRICT"),
        nullable=False,
    )
    report_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    media_type: Mapped[str] = mapped_column(String(16), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_bucket: Mapped[str] = mapped_column(String(120), nullable=False)
    storage_object_path: Mapped[str] = mapped_column(String(512), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    attachment_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=MediaAttachmentStatus.UNATTACHED.value,
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attached_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    media_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    uploader: Mapped[Profile] = relationship("Profile", lazy="raise")
    village: Mapped[Village] = relationship("Village", lazy="raise")
