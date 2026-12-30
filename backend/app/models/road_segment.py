"""RoadSegment ORM model storing base physical road geometry and attributes."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import (
    DataProvenance,
    HumanVerificationStatus,
    RoadCondition,
    RoadSurface,
    RoadType,
    enum_check_constraint,
)
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.road_node import RoadNode
    from app.models.village import Village


class RoadSegment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Physical village road segment (LineString EPSG:4326) linking two same-village nodes.

    Stores base physical infrastructure attributes separately from time-sensitive
    road observations and AI passability assessments. Parallel segments between
    the same node pair are permitted; self-loops are prevented.
    """

    __tablename__ = "road_segments"
    __table_args__ = (
        UniqueConstraint("village_id", "segment_code", name="uq_road_segments_village_seg_code"),
        UniqueConstraint("village_id", "id", name="uq_road_segments_village_id_id"),
        ForeignKeyConstraint(
            ["village_id", "start_node_id"],
            ["road_nodes.village_id", "road_nodes.id"],
            name="fk_road_segments_start_node_village",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["village_id", "end_node_id"],
            ["road_nodes.village_id", "road_nodes.id"],
            name="fk_road_segments_end_node_village",
            ondelete="RESTRICT",
        ),
        CheckConstraint("start_node_id <> end_node_id", name="no_self_loop"),
        CheckConstraint("length_m > 0", name="positive_length_m"),
        CheckConstraint("width_m IS NULL OR width_m > 0", name="positive_width_m"),
        enum_check_constraint(
            "surface", RoadSurface, constraint_name="valid_surface", nullable=True
        ),
        enum_check_constraint("road_type", RoadType, constraint_name="valid_road_type"),
        enum_check_constraint(
            "baseline_condition", RoadCondition, constraint_name="valid_baseline_condition"
        ),
        enum_check_constraint("provenance", DataProvenance, constraint_name="valid_provenance"),
        enum_check_constraint(
            "verification_status",
            HumanVerificationStatus,
            constraint_name="valid_verification_status",
        ),
        Index("ix_road_segments_start_node_id", "start_node_id"),
        Index("ix_road_segments_end_node_id", "end_node_id"),
        Index("ix_road_segments_village_waterlogging", "village_id", "waterlogging_prone"),
    )

    village_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("villages.id", ondelete="RESTRICT"),
        nullable=False,
    )
    segment_code: Mapped[str] = mapped_column(String(64), nullable=False)
    start_node_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    end_node_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="LINESTRING", srid=4326, spatial_index=True),
        nullable=False,
    )
    length_m: Mapped[float] = mapped_column(Float, nullable=False)
    width_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    surface: Mapped[str | None] = mapped_column(String(32), nullable=True)
    road_type: Mapped[str] = mapped_column(String(32), nullable=False)
    baseline_condition: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=RoadCondition.UNKNOWN.value,
    )
    is_bidirectional: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    is_bridge: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    waterlogging_prone: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    drainage_quality: Mapped[str | None] = mapped_column(String(32), nullable=True)
    physical_restrictions: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    is_closed_confirmed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    provenance: Mapped[str] = mapped_column(
        String(32), nullable=False, default=DataProvenance.UNKNOWN.value
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=HumanVerificationStatus.UNVERIFIED.value
    )
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    source_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    observed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    village: Mapped[Village] = relationship(
        "Village",
        back_populates="segments",
        lazy="raise",
    )
    # Read-only navigation relationships prevent overlapping writes to shared village_id FK
    start_node: Mapped[RoadNode] = relationship(
        "RoadNode",
        primaryjoin="and_(RoadSegment.village_id == RoadNode.village_id, RoadSegment.start_node_id == RoadNode.id)",
        foreign_keys="[RoadSegment.village_id, RoadSegment.start_node_id]",
        viewonly=True,
        lazy="raise",
    )
    end_node: Mapped[RoadNode] = relationship(
        "RoadNode",
        primaryjoin="and_(RoadSegment.village_id == RoadNode.village_id, RoadSegment.end_node_id == RoadNode.id)",
        foreign_keys="[RoadSegment.village_id, RoadSegment.end_node_id]",
        viewonly=True,
        lazy="raise",
    )
