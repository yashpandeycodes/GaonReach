"""Deterministic scenario dataset builder for Anandapur Demo Village (V-001)."""

from __future__ import annotations

from typing import Any

REFERENCE_TIMESTAMP = "2026-12-30T10:00:00+05:30"


def build_scenarios(village_id: str = "V-001") -> dict[str, dict[str, Any]]:
    """Build five deterministic scenario configuration dicts keyed by filename stem.

    All segment IDs correspond to the deliberately designed Anandapur Demo Village
    topology produced by ``village_generator.py``. Scenarios never mutate baseline
    road geometry or live observation datasets.
    """
    return {
        "normal": {
            "scenario_id": "SC-001",
            "village_id": village_id,
            "name": "Normal Conditions",
            "scenario_type": "normal",
            "is_simulation": True,
            "provenance": "simulated",
            "reference_timestamp": REFERENCE_TIMESTAMP,
            "description": (
                "Baseline dry-weather reference scenario with no simulated closures "
                "or monsoon condition overrides."
            ),
            "explanation": (
                "All connected village roads remain open under their baseline physical "
                "attributes. Used as the comparison baseline for monsoon simulations."
            ),
            "parameters": {
                "rainfall_mm_hr": 0,
                "waterlogging_level": "none",
                "seed": 42,
            },
            "affected_segments": [],
        },
        "heavy_rain": {
            "scenario_id": "SC-002",
            "village_id": village_id,
            "name": "Heavy Rainfall",
            "scenario_type": "heavy_rain",
            "is_simulation": True,
            "provenance": "simulated",
            "reference_timestamp": REFERENCE_TIMESTAMP,
            "description": (
                "Illustrative heavy monsoon rainfall affecting multiple low-lying, "
                "poorly drained, and pond-side segments across the village."
            ),
            "explanation": (
                "Simulates standing water on low-lying pond-side and earthen links, "
                "forcing detours along higher concrete/paved roads while keeping the "
                "main spine open."
            ),
            "parameters": {
                "rainfall_mm_hr": 65,
                "waterlogging_level": "moderate_to_high",
                "seed": 42,
            },
            "affected_segments": [
                {
                    "segment_id": "R-026",
                    "condition": "waterlogging",
                    "closed": True,
                    "severity": "high",
                    "reason": "Simulated overflow near Pond West Bank during heavy rainfall.",
                },
                {
                    "segment_id": "R-027",
                    "condition": "waterlogging",
                    "closed": True,
                    "severity": "high",
                    "reason": "Simulated standing water along Pond-Side Road.",
                },
                {
                    "segment_id": "R-028",
                    "condition": "muddy",
                    "closed": False,
                    "severity": "moderate",
                    "reason": "Simulated muddy earthen surface along southern field link.",
                },
                {
                    "segment_id": "R-031",
                    "condition": "waterlogging",
                    "closed": True,
                    "severity": "moderate",
                    "reason": "Simulated waterlogging on South-East Canal Edge Road.",
                },
                {
                    "segment_id": "R-018",
                    "condition": "muddy",
                    "closed": False,
                    "severity": "moderate",
                    "reason": "Simulated slippery unpaved surface on North Cluster Dirt Road.",
                },
                {
                    "segment_id": "R-038",
                    "condition": "waterlogging",
                    "closed": False,
                    "severity": "low",
                    "reason": "Simulated shallow pooling on East Agricultural Road.",
                },
            ],
        },
        "localized_waterlogging": {
            "scenario_id": "SC-003",
            "village_id": village_id,
            "name": "Localized Waterlogging",
            "scenario_type": "waterlogging",
            "is_simulation": True,
            "provenance": "simulated",
            "reference_timestamp": REFERENCE_TIMESTAMP,
            "description": (
                "Single-corridor waterlogging closure along Pond-Side Road (R-027) "
                "between Pond West Bank and Community Centre Junction."
            ),
            "explanation": (
                "Demonstrates monsoon rerouting: trips between the main entrance and "
                "the Community Centre detour onto the paved/concrete central spine "
                "via R-005 and R-029 with a longer total distance."
            ),
            "parameters": {
                "rainfall_mm_hr": 35,
                "waterlogging_level": "localized_high",
                "seed": 42,
            },
            "affected_segments": [
                {
                    "segment_id": "R-027",
                    "condition": "waterlogging",
                    "closed": True,
                    "severity": "high",
                    "reason": "Simulated localized waterlogging closure on Pond-Side Road.",
                },
                {
                    "segment_id": "R-026",
                    "condition": "waterlogging",
                    "closed": False,
                    "severity": "moderate",
                    "reason": "Simulated pooling reported adjacent to Pond West Bank.",
                },
            ],
        },
        "bridge_closure": {
            "scenario_id": "SC-004",
            "village_id": village_id,
            "name": "Canal Bridge Closure",
            "scenario_type": "custom_closure",
            "is_simulation": True,
            "provenance": "simulated",
            "reference_timestamp": REFERENCE_TIMESTAMP,
            "description": (
                "Simulated structural or flooding closure of the single Canal Bridge "
                "(R-007) linking the main village to the East Canal Cluster."
            ),
            "explanation": (
                "Demonstrates critical bottleneck vulnerability: closing R-007 "
                "disconnects the entire East Canal Cluster residential nodes and "
                "Emergency Assembly Point from the Primary Health Centre."
            ),
            "parameters": {
                "closure_cause": "simulated_bridge_inundation",
                "seed": 42,
            },
            "affected_segments": [
                {
                    "segment_id": "R-007",
                    "condition": "obstruction",
                    "closed": True,
                    "severity": "critical",
                    "reason": "Simulated canal bridge closure isolating East Canal Cluster.",
                }
            ],
        },
        "restricted_final_lane": {
            "scenario_id": "SC-005",
            "village_id": village_id,
            "name": "Restricted Final Lane (Handover Demo)",
            "scenario_type": "custom_closure",
            "is_simulation": True,
            "provenance": "simulated",
            "reference_timestamp": REFERENCE_TIMESTAMP,
            "description": (
                "Simulated restriction on the final narrow dirt lane (R-035) serving "
                "the South Dead-End Cluster (N-027)."
            ),
            "explanation": (
                "Demonstrates emergency handover point identification: the handover "
                "candidate junction N-026 remains reachable along gravel/secondary "
                "roads when R-035 is restricted for larger vehicles."
            ),
            "parameters": {
                "restriction_type": "narrow_final_lane",
                "seed": 42,
            },
            "affected_segments": [
                {
                    "segment_id": "R-035",
                    "condition": "damaged",
                    "closed": True,
                    "severity": "high",
                    "reason": "Simulated restriction on narrow final residential lane R-035.",
                }
            ],
        },
    }
