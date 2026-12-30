# GaonReach — Pilot Village Dataset Guide (Phase 1)

> **Provenance Warning:** Every file in `datasets/gis/synthetic/`, `datasets/gis/processed/`, and `datasets/gis/scenarios/` represents **synthetic, illustrative demonstration data** inspired by rural Odisha. Do not associate these records with real residents or verified real-world road conditions.

## 1. Village Design

- **Village Name:** Anandapur Demo Village
- **Village ID:** `V-001`
- **State / Country:** Odisha, India (fictional coordinates near the rural Khordha/Bhubaneswar belt)
- **Footprint:** ~1.55 km (East–West) × ~1.24 km (North–South)
- **Bounding Box (`EPSG:4326`):** `[85.8185, 20.2882, 85.8333, 20.2994]` (`[min_lon, min_lat, max_lon, max_lat]`)
- **Centre:** `[85.8259, 20.2938]` (`[longitude, latitude]`)

The layout avoids a rectangular artificial grid and mirrors a realistic rural settlement:
- **Main Spine (`N-001` → `N-008`):** West main village entrance through market, banyan tree crossing, panchayat office, east chowk, and single canal bridge.
- **Northern Loop (`N-009` → `N-018`):** Primary Health Centre, Government School, Water Tank, narrow Hanuman Temple shortcut lane, and Residential Cluster North.
- **Southern Loop (`N-019` → `N-028`):** Secondary south entry, rice mill, pond-side waterlogging-prone corridor, Community Centre, Anganwadi Centre, Post Office, and South Handover Cluster.
- **East Canal Cluster (`N-029` → `N-032`):** Residential hamlet and Emergency Assembly Point connected **solely** through Canal Bridge `R-007`.
- **Critical Spurs (`N-033`, `N-034`):** Two outer dead-end lanes for infrastructure prioritisation analysis.

## 2. Coordinate & Unit Conventions

- **CRS:** WGS84 (`EPSG:4326`)
- **Coordinate order:** strictly `[longitude, latitude]`
- **Lengths & widths:** metres (`length_m` computed via `pyproj.Geod(ellps="WGS84")`, never Euclidean distance on degrees)
- **Timestamps:** ISO 8601 with explicit timezone offset (reference time `2026-12-30T10:00:00+05:30`)
- **IDs:** stable string identifiers (`N-xxx`, `R-xxx`, `F-xxx`, `L-xxx`, `H-xxx`, `OBS-xxx`, `SC-xxx`)

## 3. Dataset Directory Layout

```text
datasets/gis/
├── synthetic/
│   ├── village.json                 # Village metadata, disclaimer, bbox, centre
│   ├── nodes.geojson                # 34 junction/access Point features
│   ├── roads.geojson                # 48 LineString road segments (geodesic length_m)
│   ├── facilities.geojson           # 8 essential facilities (offset building pts + access_node_id)
│   ├── landmarks.geojson            # 10 landmarks with local & Hindi aliases
│   ├── residential_access.geojson   # 12 anonymous residential access points
│   ├── observations.json            # 10 baseline synthetic observations (incl. stale/disputed)
│   └── dataset_metadata.json        # Version, seed, counts, generator metadata
├── processed/
│   ├── village_network.geojson      # Combined single FeatureCollection (112 unique features)
│   └── network_summary.json         # Computed statistics & demo validation results
└── scenarios/
    ├── normal.json                  # SC-001 dry-weather baseline
    ├── heavy_rain.json              # SC-002 multi-corridor monsoon impacts
    ├── localized_waterlogging.json  # SC-003 Pond-Side Road (R-027) closure
    ├── bridge_closure.json          # SC-004 Canal Bridge (R-007) closure
    └── restricted_final_lane.json   # SC-005 narrow lane (R-035) restriction
```

## 4. Schemas Summary

- **Nodes (`nodes.geojson`):** `id`, `village_id`, `name`, `node_type` (`entrance`, `junction`, `residential_access`, `facility_access`, `landmark`, `bridge`, `dead_end`, `handover_candidate`), `is_entry_point`, `is_handover_candidate`, `source`, `verification_status`.
- **Roads (`roads.geojson`):** `id`, `village_id`, `name`, `start_node_id`, `end_node_id`, `length_m`, `width_m`, `surface` (`paved`, `concrete`, `gravel`, `dirt`, `mixed`), `road_type` (`approach_road`, `main_road`, `secondary_road`, `residential_lane`, `service_road`, `agricultural_road`, `bridge`), `condition`, `is_bidirectional`, `is_bridge`, `waterlogging_prone`, `drainage_quality`, `source`, `verification_status`.
- **Facilities (`facilities.geojson`):** `id`, `village_id`, `name`, `category`, `access_node_id`, `description`, `accessibility_metadata`, `source`, `verification_status`. Building coordinates are slightly offset from `access_node_id`.
- **Landmarks (`landmarks.geojson`):** `id`, `village_id`, `name`, `local_aliases`, `hindi_aliases`, `category`, `node_id`, `description`, `source`, `verification_status`.
- **Residential Access (`residential_access.geojson`):** `id`, `village_id`, `name` (`Household Access A–L`), `node_id`, `cluster`, `source`, `verification_status`.
- **Observations (`observations.json`):** separated from permanent geometry; includes `observation_id`, `segment_id`, `condition`, `severity`, `observed_at`, `source_type`, `verification_state`, `description`, `is_synthetic`.
- **Scenarios (`scenarios/*.json`):** `scenario_id`, `village_id`, `name`, `scenario_type`, `is_simulation`, `provenance`, `description`, `explanation`, `parameters`, `affected_segments`.

## 5. Commands

### Regenerate All Synthetic Datasets (Deterministic)
From the repository root using Member 4's isolated venv:
```powershell
& "C:\volume d\hackethon\Gao\.venv-routing\Scripts\python.exe" -B -m backend.app.routing.data_generation.village_generator
```

### Run Automated Validation & Tests
```powershell
$env:PYTHONPATH = "C:\volume d\hackethon\Gao\GaonReach\backend"
& "C:\volume d\hackethon\Gao\.venv-routing\Scripts\python.exe" -B -m pytest backend/tests/routing -v -p no:cacheprovider
```

### Open the Offline Dataset Preview
Open `docs/routing/dataset-preview.html` directly in any web browser (double-click or drag into browser). It is completely self-contained with zero external network calls or API keys.

## 6. Replacing Synthetic Data with Real-World Data

1. Place raw OpenStreetMap or survey extracts in `datasets/gis/raw/`.
2. Normalize geometries to WGS84 (`EPSG:4326`, `[lon, lat]`), snap road endpoints to shared node IDs, and compute `length_m` with `pyproj.Geod`.
3. Export matching `nodes.geojson`, `roads.geojson`, `facilities.geojson`, `landmarks.geojson`, and `residential_access.geojson` files into `datasets/gis/processed/`.
4. Set accurate `source` (`osm`, `field_survey`, `government_gis`) and `verification_status` values.
5. Pass the custom directory path directly to `app.routing.dataset_loader.load_complete_network(data_dir)`.

## 7. Known Limitations

- All coordinates, widths, surfaces, and condition observations are fictional demonstration data.
- Roads are currently undirected/bidirectional (`is_bidirectional: true`). One-way restrictions can be added via `is_bidirectional: false` when needed.
- Physical road attributes do **not** encode final vehicle passability decisions; those will come from Member 3's AI/ML assessments in Phase 4.
- The offline HTML preview uses inline SVG for development inspection only; production MapLibre rendering begins in Phase 2.
