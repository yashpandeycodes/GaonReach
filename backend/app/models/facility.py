"""Essential facility ORM model linked to same-village access nodes."""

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
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import (
    DataProvenance,
    FacilityCategory,
    HumanVerificationStatus,
    enum_check_constraint,
)
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.road_node import RoadNode
    from app.models.village import Village


class Facility(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Essential village destination (health centre, school, emergency assembly)."""

    __tablename__ = "facilities"
    __table_args__ = (
        UniqueConstraint("village_id", "facility_code", name="uq_facilities_village_fac_code"),
        ForeignKeyConstraint(
            ["village_id", "access_node_id"],
            ["road_nodes.village_id", "road_nodes.id"],
            name="fk_facilities_access_node_village",
            ondelete="RESTRICT",
        ),
        enum_check_constraint("category", FacilityCategory, constraint_name="valid_category"),
        enum_check_constraint("provenance", DataProvenance, constraint_name="valid_provenance"),
        enum_check_constraint(
            "verification_status",
            HumanVerificationStatus,
            constraint_name="valid_verification_status",
        ),
        Index("ix_facilities_village_category", "village_id", "category"),
        Index("ix_facilities_access_node_id", "access_node_id"),
    )

    village_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("villages.id", ondelete="RESTRICT"),
        nullable=False,
    )
    facility_code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    access_node_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=True),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    accessibility_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    is_operational: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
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

    village: Mapped[Village] = relationship("Village", lazy="raise")
    access_node: Mapped[RoadNode] = relationship(
        "RoadNode",
        primaryjoin="and_(Facility.village_id == RoadNode.village_id, Facility.access_node_id == RoadNode.id)",
        foreign_keys="[Facility.village_id, Facility.access_node_id]",
        viewonly=True,
        lazy="raise",
    )
