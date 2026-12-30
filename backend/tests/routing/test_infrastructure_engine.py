from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.routing.demo_infrastructure import main as infrastructure_cli_main
from app.routing.graph_builder import RoadGraphBuilder
from app.routing.infrastructure import InfrastructureEngine
from app.routing.interfaces import (
    GeoJSONLineString,
    GeoJSONPoint,
    RoadNode,
    RoadSegment,
)
from app.routing.simulation.scenario_loader import load_simulation_config


def build_engine(
    node_ids: list[str],
    roads: list[tuple[str, str, str, float, float]],
    *,
    residential: dict[str, str] | None = None,
    facilities: dict[str, str] | None = None,
    scenarios_dir: Path | None = None,
) -> InfrastructureEngine:
    nodes = [
        RoadNode(
            node_id=node_id,
            name=f"Node {node_id}",
            geometry=GeoJSONPoint(
                coordinates=(85.8 + index * 0.0001, 20.2 + index * 0.0001)
            ),
            node_type="endpoint",
        )
        for index, node_id in enumerate(node_ids)
    ]
    node_by_id = {node.node_id: node for node in nodes}
    segments: list[RoadSegment] = []
    for segment_id, start, end, length, width in roads:
        start_xy = node_by_id[start].geometry.coordinates
        end_xy = node_by_id[end].geometry.coordinates
        segments.append(
            RoadSegment(
                segment_id=segment_id,
                from_node_id=start,
                to_node_id=end,
                bidirectional=True,
                geometry=GeoJSONLineString(
                    coordinates=[start_xy, end_xy]
                ),
                length_m=length,
                width_m=width,
                surface="paved",
                condition="normal",
            )
        )
    graph = RoadGraphBuilder().build_from_models(
        nodes,
        segments,
        village_id="V-TEST",
        village_name="Synthetic test network",
        provenance="synthetic",
    )
    residential_fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [85.81, 20.21]},
                "properties": {"id": rid, "node_id": node, "cluster": "test"},
            }
            for rid, node in (residential or {}).items()
        ],
    }
    facilities_fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [85.81, 20.21]},
                "properties": {
                    "id": fid,
                    "name": fid,
                    "category": "health_centre",
                    "access_node_id": node,
                },
            }
            for fid, node in (facilities or {}).items()
        ],
    }
    return InfrastructureEngine.from_network_data(
        graph,
        facilities_fc=facilities_fc,
        residential_fc=residential_fc,
        scenarios_dir=scenarios_dir,
    )


def write_empty_scenario_set(scenarios_dir: Path) -> None:
    scenarios_dir.mkdir()
    (scenarios_dir / "simulation_config.json").write_text(
        json.dumps(load_simulation_config()), encoding="utf-8"
    )
    for scenario in ("normal", "heavy_rain", "extreme_rain"):
        (scenarios_dir / f"{scenario}.json").write_text(
            json.dumps(
                {
                    "scenario_id": scenario,
                    "name": scenario,
                    "scenario_type": scenario,
                    "severity_index": 0,
                    "affected_segments": [],
                }
            ),
            encoding="utf-8",
        )


def test_structural_bridges_deduplicate_bidirectional_edges_and_preserve_parallel_roads() -> None:
    engine = build_engine(
        ["A", "B", "C"],
        [
            ("R-AB", "A", "B", 10, 4),
            ("R-BC-1", "B", "C", 10, 4),
            ("R-BC-2", "B", "C", 12, 4),
        ],
    )

    bridges = engine.find_structural_bridges()
    assert [bridge.segment_id for bridge in bridges] == ["R-AB"]
    assert len(bridges[0].geometry["coordinates"]) == 2
    assert bridges[0].is_physical_bridge is False
    assert bridges[0].component_count_after == 2
    assert len(engine.calculate_edge_centrality()) == 3


def test_segment_failure_measures_detour_without_isolating_destinations() -> None:
    engine = build_engine(
        ["O", "A", "B", "D", "X"],
        [
            ("R-OA", "O", "A", 5, 4),
            ("R-AD", "A", "D", 5, 4),
            ("R-OB", "O", "B", 10, 4),
            ("R-BD", "B", "D", 10, 4),
        ],
        residential={"H-1": "D", "H-UNREACHABLE": "X"},
        facilities={"F-1": "D"},
    )

    result = engine.analyse_segment_failure(
        "R-OA", origin_node_id="O", vehicle="ambulance"
    )

    assert result.status == "evaluated"
    assert result.is_simulated is True
    assert result.newly_isolated_residential_ids == []
    assert result.newly_inaccessible_facility_ids == []
    assert result.destinations_with_detour == 2
    assert result.average_additional_distance_m == 10
    assert result.alternative_connection_available is True
    assert result.newly_isolated_residential_ids.count("H-UNREACHABLE") == 0


def test_vehicle_specific_width_constraints_change_failure_impact() -> None:
    engine = build_engine(
        ["O", "A", "B", "D"],
        [
            ("R-WIDE", "O", "A", 10, 4),
            ("R-WIDE-END", "A", "D", 10, 4),
            ("R-NARROW", "O", "B", 2, 2),
            ("R-NARROW-END", "B", "D", 2, 2),
        ],
        residential={"H-1": "D"},
    )

    ambulance = engine.analyse_segment_failure(
        "R-WIDE", origin_node_id="O", vehicle="ambulance"
    )
    two_wheeler = engine.analyse_segment_failure(
        "R-WIDE", origin_node_id="O", vehicle="two_wheeler"
    )

    assert ambulance.newly_isolated_residential_ids == ["H-1"]
    assert two_wheeler.newly_isolated_residential_ids == []
    assert two_wheeler.alternative_connection_available is True


def test_closed_roads_are_not_double_counted_as_failure_impacts() -> None:
    engine = build_engine(
        ["O", "D"],
        [("R-OD", "O", "D", 10, 4)],
        residential={"H-1": "D"},
    )

    result = engine.analyse_segment_failure(
        "R-OD",
        origin_node_id="O",
        scenario="custom_closure",
        scenario_overrides=[{"segment_id": "R-OD", "closed": True}],
    )

    assert result.status == "already_restricted"
    assert result.newly_isolated_residential_ids == []


def test_restoring_simulated_road_is_non_destructive_and_reconnects_actual_destinations() -> None:
    engine = build_engine(
        ["O", "A", "D"],
        [("R-OA", "O", "A", 10, 4), ("R-AD", "A", "D", 10, 4)],
        residential={"H-1": "D"},
        facilities={"F-1": "D"},
    )
    original_edges = engine.road_graph.graph.number_of_edges()
    original_segments = engine.road_graph.get_physical_segments()

    result = engine.simulate_road_restoration(
        "R-AD",
        scenario="custom_closure",
        origin_node_id="O",
        custom_closed_segment_ids=["R-AD"],
    )

    assert result.newly_reconnected_residential_ids == ["H-1"]
    assert result.newly_reconnected_facility_ids == ["F-1"]
    assert result.accessibility_change_percentage_points == 100
    assert result.is_simulated is True
    assert engine.road_graph.graph.number_of_edges() == original_edges
    assert engine.road_graph.get_physical_segments() == original_segments


def test_two_road_restoration_dependency_is_detected_with_bounded_search() -> None:
    engine = build_engine(
        ["O", "A", "B", "D"],
        [
            ("R-OA", "O", "A", 5, 4),
            ("R-AB", "A", "B", 5, 4),
            ("R-BD", "B", "D", 5, 4),
        ],
        residential={"H-1": "D"},
    )

    result = engine.analyse_restoration_pairs(
        scenario="custom_closure",
        origin_node_id="O",
        scenario_overrides=[
            {"segment_id": "R-AB", "closed": True},
            {"segment_id": "R-BD", "closed": True},
        ],
        max_candidate_segments=2,
        max_combinations=1,
    )

    assert result["search_complete"] is True
    assert result["evaluated_combination_count"] == 1
    assert result["multi_road_dependencies"][0]["segment_ids"] == ["R-AB", "R-BD"]
    assert result["multi_road_dependencies"][0]["newly_reconnected_residential_ids"] == ["H-1"]


def test_restoration_pair_search_rejects_unbounded_limits() -> None:
    engine = build_engine(
        ["O", "A"],
        [("R-OA", "O", "A", 5, 4)],
    )

    with pytest.raises(ValueError, match="2-12 candidates and 1-66 combinations"):
        engine.analyse_restoration_pairs(max_candidate_segments=13)


def test_origin_is_not_reported_as_an_ordinary_junction_failure() -> None:
    engine = build_engine(
        ["O", "D"],
        [("R-OD", "O", "D", 10, 4)],
        residential={"H-1": "D"},
    )

    result = engine.analyse_junction_failure("O", origin_node_id="O")

    assert result.removed_origin is True
    assert result.affected_residential_ids == []
    assert result.component_count_before == result.component_count_after


def test_priority_scores_are_bounded_and_ties_are_deterministic() -> None:
    engine = build_engine(
        ["O", "A", "B"],
        [
            ("R-OB", "O", "B", 10, 4),
            ("R-OA", "O", "A", 10, 4),
        ],
        residential={"H-A": "A", "H-B": "B"},
    )

    first = engine.rank_critical_roads(origin_node_id="O", vehicle="car")
    second = engine.rank_critical_roads(origin_node_id="O", vehicle="car")

    assert all(0 <= result.priority_score <= 100 for result in first)
    assert [result.segment_id for result in first] == [
        result.segment_id for result in second
    ]
    assert len({result.rank for result in first}) == len(first)


def test_vehicle_comparison_keeps_all_critical_ids_when_display_is_truncated() -> None:
    engine = build_engine(
        ["O", "A", "B"],
        [
            ("R-OA", "O", "A", 10, 4),
            ("R-OB", "O", "B", 10, 4),
        ],
        residential={"H-A": "A", "H-B": "B"},
    )

    ambulance = engine.compare_vehicle_criticality(
        origin_node_id="O", top=1
    )["vehicles"]["ambulance"]

    assert len(ambulance["top_road_priorities"]) == 1
    assert ambulance["critical_segment_ids"] == ["R-OA", "R-OB"]
    assert ambulance["newly_isolated_residential_ids"] == ["H-A", "H-B"]


def test_exports_are_valid_geojson_and_include_decision_context(tmp_path) -> None:
    scenarios_dir = tmp_path / "scenarios"
    write_empty_scenario_set(scenarios_dir)
    engine = build_engine(
        ["O", "D"],
        [("R-OD", "O", "D", 10, 4)],
        residential={"H-1": "D"},
        scenarios_dir=scenarios_dir,
    )

    outputs = engine.export_geojson(
        tmp_path, origin_node_id="O", vehicle="ambulance", top=1
    )

    assert {
        "critical_roads.geojson",
        "critical_junctions.geojson",
        "structural_bridges.geojson",
        "vulnerability_overlay.geojson",
        "restoration_candidates.geojson",
        "isolated_destinations.geojson",
        "infrastructure_summary.json",
        "road_priority_ranking.json",
        "vehicle_comparison.json",
        "scenario_comparison.json",
    } == set(outputs)
    overlay = json.loads(
        (tmp_path / "vulnerability_overlay.geojson").read_text(encoding="utf-8")
    )
    assert overlay["type"] == "FeatureCollection"
    feature = overlay["features"][0]
    assert feature["geometry"]["type"] == "LineString"
    assert feature["geometry"]["coordinates"] == [
        [85.8, 20.2],
        [85.8001, 20.2001],
    ]
    assert feature["properties"]["segment_id"] == "R-OD"
    assert feature["properties"]["is_simulated"] is True


def test_restoration_preview_exports_physical_road_geometry(tmp_path) -> None:
    engine = InfrastructureEngine.from_dataset()

    engine.export_geojson(
        tmp_path,
        origin_node_id="N-001",
        vehicle="ambulance",
        scenario="heavy_rain",
    )

    restoration = json.loads(
        (tmp_path / "restoration_candidates.geojson").read_text(encoding="utf-8")
    )
    assert restoration["features"]
    assert all(feature["geometry"]["coordinates"] for feature in restoration["features"])


def test_cli_reports_invalid_restoration_without_a_traceback(capsys) -> None:
    with pytest.raises(SystemExit) as error:
        infrastructure_cli_main(["--restore", "R-001", "--scenario", "normal"])

    captured = capsys.readouterr()
    assert error.value.code == 2
    assert "not restricted in scenario 'normal'" in captured.err
    assert "Traceback" not in captured.err
    assert captured.out == ""
