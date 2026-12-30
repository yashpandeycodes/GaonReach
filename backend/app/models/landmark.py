"""Village landmark ORM model with multilingual Unicode aliases for voice matching."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    Boolean,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import DataProvenance, HumanVerificationStatus, enum_check_constraint
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.road_node import RoadNode
    from app.models.village import Village


class Landmark(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Named village landmark with local and Hindi Unicode aliases."""

    __tablename__ = "landmarks"
    __table_args__ = (
        UniqueConstraint("village_id", "landmark_code", name="uq_landmarks_village_lmk_code"),
        UniqueConstraint("village_id", "id", name="uq_landmarks_village_id_id"),
        ForeignKeyConstraint(
            ["village_id", "node_id"],
            ["road_nodes.village_id", "road_nodes.id"],
            name="fk_landmarks_node_village",
            ondelete="RESTRICT",
        ),
        enum_check_constraint("provenance", DataProvenance, constraint_name="valid_provenance"),
        enum_check_constraint(
            "verification_status",
            HumanVerificationStatus,
            constraint_name="valid_verification_status",
        ),
        Index("ix_landmarks_village_category", "village_id", "category"),
        Index("ix_landmarks_node_id", "node_id"),
    )

    village_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("villages.id", ondelete="RESTRICT"),
        nullable=False,
    )
    landmark_code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    node_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=True),
        nullable=False,
    )
    local_aliases: Mapped[list[str]] = mapped_column(
        ARRAY(String(160)),
        nullable=False,
        default=list,
    )
    hindi_aliases: Mapped[list[str]] = mapped_column(
        ARRAY(String(160)),
        nullable=False,
        default=list,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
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

    village: Mapped[Village] = relationship("Village", lazy="raise")
    node: Mapped[RoadNode | None] = relationship(
        "RoadNode",
        primaryjoin="and_(Landmark.village_id == RoadNode.village_id, Landmark.node_id == RoadNode.id)",
        foreign_keys="[Landmark.village_id, Landmark.node_id]",
        viewonly=True,
        lazy="raise",
    )
