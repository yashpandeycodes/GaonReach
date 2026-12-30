"""GaonReach Monsoon Reachability Simulator package (Phase 6)."""

from .accessibility_metrics import compute_accessibility_metrics
from .comparison import compare_baseline_and_simulated_routes
from .engine import DEFAULT_DEMO_REFERENCE_TIME, MonsoonSimulator
from .explanations import build_simulation_explanations
from .export import build_simulation_map_overlays
from .models import (
    SIMULATION_LIMITATIONS,
    MonsoonSimulationRequest,
    RoadVulnerabilityResult,
    ScenarioType,
    TemporarySegmentState,
)
from .network_impact import compute_village_network_impact
from .overrides import build_scenario_segment_states
from .rainfall_model import evaluate_condition_transition
from .scenario_loader import load_scenario_definition, load_simulation_config
from .vulnerability import compute_segment_vulnerability

__all__ = [
    "DEFAULT_DEMO_REFERENCE_TIME",
    "SIMULATION_LIMITATIONS",
    "ScenarioType",
    "TemporarySegmentState",
    "MonsoonSimulationRequest",
    "RoadVulnerabilityResult",
    "MonsoonSimulator",
    "load_simulation_config",
    "load_scenario_definition",
    "compute_segment_vulnerability",
    "evaluate_condition_transition",
    "build_scenario_segment_states",
    "compute_village_network_impact",
    "compute_accessibility_metrics",
    "compare_baseline_and_simulated_routes",
    "build_simulation_explanations",
    "build_simulation_map_overlays",
]
