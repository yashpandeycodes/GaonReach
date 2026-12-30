"""SimulationHistory ORM model isolating non-destructive Monsoon Simulator runs."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import (
    DataProvenance,
    SimulationScenarioType,
    VehicleCategory,
    enum_check_constraint,
)
from app.models.mixins import CreatedAtMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.profile import Profile
    from app.models.road_node import RoadNode
    from app.models.village import Village


class SimulationHistory(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Isolated audit log of Monsoon Reachability Simulator executions.

    Strict invariants:
        - provenance MUST remain 'simulated' and is_simulated MUST remain TRUE.
        - Live road_segments and road_observations tables are never mutated by simulations.
        - scenario_code (e.g. SC-001) remains separate from scenario_type (10-value
          database storage union of Phase 0B HTTP + Member 4 runtime ScenarioType).
    """

    __tablename__ = "simulation_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["village_id", "origin_node_id"],
            ["road_nodes.village_id", "road_nodes.id"],
            name="fk_sim_history_origin_village",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["village_id", "destination_node_id"],
            ["road_nodes.village_id", "road_nodes.id"],
            name="fk_sim_history_dest_village",
            ondelete="RESTRICT",
        ),
        CheckConstraint("provenance = 'simulated'", name="simulation_provenance"),
        CheckConstraint("is_simulated IS TRUE", name="must_be_simulated"),
        enum_check_constraint(
            "scenario_type", SimulationScenarioType, constraint_name="valid_scenario_type"
        ),
        enum_check_constraint(
            "vehicle_category", VehicleCategory, constraint_name="valid_vehicle"
        ),
        enum_check_constraint("provenance", DataProvenance, constraint_name="valid_provenance"),
        Index("ix_simulation_history_village_created", "village_id", "created_at"),
        Index("ix_simulation_history_scenario_code", "village_id", "scenario_code"),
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
    scenario_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    scenario_type: Mapped[str] = mapped_column(String(32), nullable=False)
    is_preset: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    vehicle_category: Mapped[str] = mapped_column(String(24), nullable=False)
    origin_node_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    destination_node_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    affected_segments_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    baseline_result_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    simulated_result_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    disconnected_destinations_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    comparison_metrics: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    provenance: Mapped[str] = mapped_column(
        String(32), nullable=False, default=DataProvenance.SIMULATED.value
    )
    is_simulated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    requester: Mapped[Profile | None] = relationship("Profile", lazy="raise")
    village: Mapped[Village] = relationship("Village", lazy="raise")
    origin_node: Mapped[RoadNode | None] = relationship(
        "RoadNode",
        primaryjoin="and_(SimulationHistory.village_id == RoadNode.village_id, SimulationHistory.origin_node_id == RoadNode.id)",
        foreign_keys="[SimulationHistory.village_id, SimulationHistory.origin_node_id]",
        viewonly=True,
        lazy="raise",
    )
    destination_node: Mapped[RoadNode | None] = relationship(
        "RoadNode",
        primaryjoin="and_(SimulationHistory.village_id == RoadNode.village_id, SimulationHistory.destination_node_id == RoadNode.id)",
        foreign_keys="[SimulationHistory.village_id, SimulationHistory.destination_node_id]",
        viewonly=True,
        lazy="raise",
    )
