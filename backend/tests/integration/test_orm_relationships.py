"""Tests for ORM mapper configuration, relationship isolation, and composite FKs."""

from __future__ import annotations

import warnings

from sqlalchemy import ForeignKeyConstraint
from sqlalchemy.orm import configure_mappers

import app.models  # noqa: F401
from app.database.base import Base
from app.models import (
    AIAnalysis,
    Facility,
    Landmark,
    Profile,
    Report,
    ReportMedia,
    ResidentialAccessPoint,
    RoadNode,
    RoadObservation,
    RoadSegment,
    RouteHistory,
    SimulationHistory,
    Verification,
    Village,
)


def test_configure_mappers_succeeds_without_warnings() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        configure_mappers()

    sa_warnings = [
        w for w in caught if "SAWarning" in w.category.__name__ or "overlap" in str(w.message).lower()
    ]
    assert sa_warnings == [], [str(w.message) for w in sa_warnings]


def test_all_relationships_use_explicit_async_safe_loading() -> None:
    models = (
        Profile,
        Village,
        RoadNode,
        RoadSegment,
        Facility,
        Landmark,
        ResidentialAccessPoint,
        RoadObservation,
        Report,
        ReportMedia,
        AIAnalysis,
        Verification,
        RouteHistory,
        SimulationHistory,
    )
    for model_cls in models:
        for rel in model_cls.__mapper__.relationships:
            assert rel.lazy == "raise", (
                f"{model_cls.__name__}.{rel.key} must use lazy='raise' for async safety"
            )


def test_road_segment_and_cross_village_composite_foreign_keys() -> None:
    seg_table = Base.metadata.tables["road_segments"]
    fk_pairs = {
        tuple(fk.column_keys)
        for fk in seg_table.constraints
        if isinstance(fk, ForeignKeyConstraint)
    }
    assert ("village_id", "start_node_id") in fk_pairs
    assert ("village_id", "end_node_id") in fk_pairs

    for table_name, expected_cols in (
        ("facilities", ("village_id", "access_node_id")),
        ("landmarks", ("village_id", "node_id")),
        ("residential_access_points", ("village_id", "node_id")),
        ("road_observations", ("village_id", "segment_id")),
        ("road_observations", ("village_id", "report_id")),
        ("reports", ("village_id", "segment_id")),
        ("reports", ("village_id", "landmark_id")),
        ("report_media", ("village_id", "report_id")),
        ("ai_analyses", ("report_id", "media_id")),
        ("route_history", ("village_id", "origin_node_id")),
        ("route_history", ("village_id", "destination_node_id")),
        ("simulation_history", ("village_id", "origin_node_id")),
        ("simulation_history", ("village_id", "destination_node_id")),
    ):
        tbl = Base.metadata.tables[table_name]
        fks = {
            tuple(c.column_keys)
            for c in tbl.constraints
            if isinstance(c, ForeignKeyConstraint)
        }
        assert expected_cols in fks, f"Missing composite FK {expected_cols} on {table_name}"
