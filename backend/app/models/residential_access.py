"""Privacy-restricted residential access point ORM model (no resident PII)."""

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
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import DataProvenance, HumanVerificationStatus, enum_check_constraint
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.road_node import RoadNode
    from app.models.village import Village


class ResidentialAccessPoint(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Anonymous residential cluster access point restricted to responder/admin APIs.

    Privacy design:
        Stores only an anonymized cluster label and access-node linkage.
        Resident names, phone numbers, and household details are intentionally absent.
        Future Phase 2D/3 RLS policies and service guards restrict non-synthetic rows
        to authenticated emergency_responder and administrator roles.
    """

    __tablename__ = "residential_access_points"
    __table_args__ = (
        UniqueConstraint("village_id", "access_code", name="uq_res_access_village_code"),
        ForeignKeyConstraint(
            ["village_id", "node_id"],
            ["road_nodes.village_id", "road_nodes.id"],
            name="fk_res_access_node_village",
            ondelete="RESTRICT",
        ),
        enum_check_constraint("provenance", DataProvenance, constraint_name="valid_provenance"),
        enum_check_constraint(
            "verification_status",
            HumanVerificationStatus,
            constraint_name="valid_verification_status",
        ),
        Index("ix_residential_access_points_node_id", "node_id"),
    )

    village_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("villages.id", ondelete="RESTRICT"),
        nullable=False,
    )
    access_code: Mapped[str] = mapped_column(String(64), nullable=False)
    restricted_label: Mapped[str] = mapped_column(String(160), nullable=False)
    cluster_name: Mapped[str] = mapped_column(String(120), nullable=False)
    node_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=True),
        nullable=False,
    )
    provenance: Mapped[str] = mapped_column(
        String(32), nullable=False, default=DataProvenance.SYNTHETIC.value
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=HumanVerificationStatus.UNVERIFIED.value
    )
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    source_name: Mapped[str | None] = mapped_column(String(64), nullable=True)

    village: Mapped[Village] = relationship("Village", lazy="raise")
    node: Mapped[RoadNode] = relationship(
        "RoadNode",
        primaryjoin="and_(ResidentialAccessPoint.village_id == RoadNode.village_id, ResidentialAccessPoint.node_id == RoadNode.id)",
        foreign_keys="[ResidentialAccessPoint.village_id, ResidentialAccessPoint.node_id]",
        viewonly=True,
        lazy="raise",
    )
