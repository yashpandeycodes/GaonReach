"""RouteHistory ORM model recording vehicle-aware route calculation snapshots."""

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
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import RoutingOutcome, VehicleCategory, enum_check_constraint
from app.models.mixins import CreatedAtMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.profile import Profile
    from app.models.road_node import RoadNode
    from app.models.village import Village


class RouteHistory(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Historical audit snapshot of route, alternative, and handover calculations.

    Supports infeasible outcomes (no_feasible_route, insufficient_evidence) with
    nullable distance/duration/recommended_route fields (never fabricated zeros).
    Non-synthetic records with contains_residential_access=true require restricted
    responder/admin access control.
    """

    __tablename__ = "route_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["village_id", "origin_node_id"],
            ["road_nodes.village_id", "road_nodes.id"],
            name="fk_route_history_origin_village",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["village_id", "destination_node_id"],
            ["road_nodes.village_id", "road_nodes.id"],
            name="fk_route_history_dest_village",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "total_distance_m IS NULL OR total_distance_m >= 0.0",
            name="nonneg_distance",
        ),
        CheckConstraint(
            "estimated_duration_s IS NULL OR estimated_duration_s >= 0.0",
            name="nonneg_duration",
        ),
        enum_check_constraint(
            "vehicle_category", VehicleCategory, constraint_name="valid_vehicle"
        ),
        enum_check_constraint("outcome", RoutingOutcome, constraint_name="valid_outcome"),
        Index("ix_route_history_village_created", "village_id", "created_at"),
        Index("ix_route_history_requester_id", "requester_id"),
    )

    requester_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    village_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("villages.id", ondelete="RESTRICT"),
        nullable=False,
    )
    vehicle_category: Mapped[str] = mapped_column(String(24), nullable=False)
    origin_node_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    destination_node_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    total_distance_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimated_duration_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    recommended_route_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    alternatives_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    handover_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    evidence_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    algorithm_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    contains_residential_access: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    requester: Mapped[Profile | None] = relationship("Profile", lazy="raise")
    village: Mapped[Village] = relationship("Village", lazy="raise")
    origin_node: Mapped[RoadNode | None] = relationship(
        "RoadNode",
        primaryjoin="and_(RouteHistory.village_id == RoadNode.village_id, RouteHistory.origin_node_id == RoadNode.id)",
        foreign_keys="[RouteHistory.village_id, RouteHistory.origin_node_id]",
        viewonly=True,
        lazy="raise",
    )
    destination_node: Mapped[RoadNode | None] = relationship(
        "RoadNode",
        primaryjoin="and_(RouteHistory.village_id == RoadNode.village_id, RouteHistory.destination_node_id == RoadNode.id)",
        foreign_keys="[RouteHistory.village_id, RouteHistory.destination_node_id]",
        viewonly=True,
        lazy="raise",
    )
