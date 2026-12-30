"""RoadNode ORM model preserving Member 4 topological node types and village scoping."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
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
    NodeType,
    enum_check_constraint,
)
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.village import Village


class RoadNode(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Topological junction, entrance, bridge, facility, or handover node (EPSG:4326)."""

    __tablename__ = "road_nodes"
    __table_args__ = (
        UniqueConstraint("village_id", "node_code", name="uq_road_nodes_village_node_code"),
        UniqueConstraint("village_id", "id", name="uq_road_nodes_village_id_id"),
        enum_check_constraint("node_type", NodeType, constraint_name="valid_node_type"),
        enum_check_constraint("provenance", DataProvenance, constraint_name="valid_provenance"),
        enum_check_constraint(
            "verification_status",
            HumanVerificationStatus,
            constraint_name="valid_verification_status",
        ),
        Index("ix_road_nodes_village_node_type", "village_id", "node_type"),
    )

    village_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("villages.id", ondelete="RESTRICT"),
        nullable=False,
    )
    node_code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    node_type: Mapped[str] = mapped_column(String(32), nullable=False)
    geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=True),
        nullable=False,
    )
    is_entry_point: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    is_handover_candidate: Mapped[bool] = mapped_column(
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
        back_populates="nodes",
        lazy="raise",
    )
