"""Determinism and integrity tests for village_generator."""

from __future__ import annotations

import json
from pathlib import Path

from app.routing.data_generation.village_generator import (
    DEFAULT_DATASETS_DIR,
    generate_all_datasets,
)


def test_regeneration_is_deterministic(tmp_path: Path) -> None:
    generate_all_datasets(tmp_path)
    for rel in (
        "synthetic/village.json",
        "synthetic/nodes.geojson",
        "synthetic/roads.geojson",
        "synthetic/facilities.geojson",
        "synthetic/landmarks.geojson",
        "synthetic/residential_access.geojson",
        "synthetic/observations.json",
        "synthetic/dataset_metadata.json",
        "processed/village_network.geojson",
        "processed/network_summary.json",
        "scenarios/normal.json",
        "scenarios/heavy_rain.json",
        "scenarios/localized_waterlogging.json",
        "scenarios/bridge_closure.json",
        "scenarios/restricted_final_lane.json",
    ):
        expected = (DEFAULT_DATASETS_DIR / rel).read_text(encoding="utf-8")
        actual = (tmp_path / rel).read_text(encoding="utf-8")
        assert actual == expected, f"Non-deterministic output in {rel}"


def test_combined_network_has_no_duplicate_features() -> None:
    combined = json.loads(
        (DEFAULT_DATASETS_DIR / "processed" / "village_network.geojson").read_text(
            encoding="utf-8"
        )
    )
    keys = [
        (f["properties"]["feature_type"], f["properties"]["id"])
        for f in combined["features"]
    ]
    assert len(keys) == len(set(keys))
    # 34 nodes + 48 roads + 8 facilities + 10 landmarks + 12 residential = 112
    assert len(keys) == 112
