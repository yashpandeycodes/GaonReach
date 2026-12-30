# GaonReach — Monsoon Reachability Simulator Guide (Phase 6)

> **Disclaimer:** The Monsoon Reachability Simulator is a **scenario-based accessibility simulator** for hackathon demonstration. Rainfall intensity (`0–100`) is a synthetic severity index—not measured mm/hr, flood depth, or a meteorological/hydrological forecast.

## 1. Architecture (`backend/app/routing/simulation/`)
```text
Baseline Road Graph (immutable)
  → Scenario Loader & Config (simulation_config.json + scenarios/*.json)
  → Synthetic Vulnerability Model (vulnerability.py)
  → Deterministic Condition Transition Engine (rainfall_model.py)
  → Request-Local Overrides (overrides.py)
  → Phase 4/5 Vehicle Routing, Alternatives, Reachability & Handover
  → Before/After Comparison, Metrics, Explanations & GeoJSON Overlays
```

## 2. Vulnerability & Condition Transition Formulas
- **Vulnerability Index (0–100):** Bounded weighted sum of documented Phase 1 attributes (`waterlogging_prone: 35`, `drainage_quality=poor: 25` / `fair: 10`, `surface=dirt: 20` / `gravel|mixed: 10`, baseline `damaged|muddy: 15`, `potholes: 10`, `waterlogging: 20` when not already flagged `waterlogging_prone`).
- **Scenario Impact Index (0–100):** `vulnerability_index * rainfall_intensity / 100`.
- **Thresholds (`simulation_config.json`):** `caution >= 20`, `degraded >= 38`, `waterlogging >= 50` (for `waterlogging_prone`), `restricted >= 65` (closed), `closed >= 80` (closed).
- **Precedence:** Request `excluded_segment_ids` > `custom_overrides` > scenario JSON `affected_segments` > dynamic rainfall transitions.
- **State Isolation:** All calculations run on request-local graph views/copies; baseline graphs, datasets, and observations are never mutated.
