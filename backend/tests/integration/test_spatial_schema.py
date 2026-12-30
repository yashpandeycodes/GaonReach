"""Tests for PostGIS geometry types, SRID 4326, and non-redundant GiST indexes."""

from __future__ import annotations

from geoalchemy2 import Geometry

import app.models  # noqa: F401
from app.database.base import Base

EXPECTED_SPATIAL_COLUMNS = {
    ("villages", "center_geom"): "POINT",
    ("road_nodes", "geom"): "POINT",
    ("road_segments", "geom"): "LINESTRING",
    ("facilities", "geom"): "POINT",
    ("landmarks", "geom"): "POINT",
    ("residential_access_points", "geom"): "POINT",
    ("reports", "gps_geom"): "POINT",
}


def test_spatial_columns_use_srid_4326_and_correct_geometry_types() -> None:
    found_spatial: dict[tuple[str, str], str] = {}
    for table_name, table in Base.metadata.tables.items():
        for col in table.columns:
            if isinstance(col.type, Geometry):
                found_spatial[(table_name, col.name)] = col.type.geometry_type
                assert col.type.srid == 4326, f"{table_name}.{col.name} must use SRID 4326"

    assert found_spatial == EXPECTED_SPATIAL_COLUMNS


def test_each_spatial_column_has_exactly_one_gist_index() -> None:
    for table_name, col_name in EXPECTED_SPATIAL_COLUMNS:
        table = Base.metadata.tables[table_name]
        gist_indexes = [
            idx
            for idx in table.indexes
            if col_name in [c.name for c in idx.columns]
            and idx.dialect_options.get("postgresql", {}).get("using") == "gist"
        ]
        assert len(gist_indexes) == 1, (
            f"Expected exactly 1 GiST index on {table_name}.{col_name}, found {len(gist_indexes)}"
        )
