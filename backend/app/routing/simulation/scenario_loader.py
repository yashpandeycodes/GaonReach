"""Scenario configuration and simulation_config.json loader."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..exceptions import InvalidScenarioError

DEFAULT_SCENARIOS_DIR = (
    Path(__file__).resolve().parents[4] / "datasets" / "gis" / "scenarios"
)


def load_simulation_config(scenarios_dir: Path | str | None = None) -> dict[str, Any]:
    """Load synthetic vulnerability weights and transition thresholds."""
    base = Path(scenarios_dir) if scenarios_dir is not None else DEFAULT_SCENARIOS_DIR
    path = base / "simulation_config.json"
    if not path.is_file():
        raise FileNotFoundError(f"simulation_config.json not found at {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_scenario_definition(
    scenario_name: str,
    *,
    scenarios_dir: Path | str | None = None,
    sim_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Load a scenario JSON or synthesize an empty custom_closure container."""
    normalized = scenario_name.strip().lower()
    if normalized.endswith(".json"):
        normalized = normalized[:-5]

    cfg = sim_config or load_simulation_config(scenarios_dir)
    default_intensities: dict[str, float] = cfg.get("default_scenario_intensities", {})

    if normalized == "custom_closure":
        return {
            "scenario_id": "SC-CUSTOM",
            "village_id": "V-001",
            "name": "Custom Road Closure",
            "scenario_type": "custom_closure",
            "severity_index": float(default_intensities.get("custom_closure", 0)),
            "is_simulation": True,
            "provenance": "simulated",
            "description": "User-selected temporary road closure simulation.",
            "affected_segments": [],
        }

    base = Path(scenarios_dir) if scenarios_dir is not None else DEFAULT_SCENARIOS_DIR
    path = base / f"{normalized}.json"
    if not path.is_file():
        raise InvalidScenarioError(
            f"Unsupported or missing scenario '{scenario_name}'.",
            details={"scenario": scenario_name},
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InvalidScenarioError(
            f"Invalid JSON in scenario file {path.name}: {exc}",
            details={"scenario": scenario_name},
        ) from exc

    if "severity_index" not in data:
        data["severity_index"] = float(default_intensities.get(normalized, 0.0))
    return data
