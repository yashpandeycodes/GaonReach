# GaonReach — Proposed Routing & GIS Data Contracts

> **Status:** Proposal for Member 2 (Backend/Database) and Member 3 (AI/ML) review.  
> Official shared contracts are owned by Member 2. Do not treat this file as final until ratified.

## Conventions

1. **Coordinate System & Order:** Strict GeoJSON **WGS84 (`EPSG:4326`)** with `[longitude, latitude]`.
2. **Units:** Distances and road widths are in **metres** (`length_m`, `width_m`, `distance_m`, `total_distance_m`, `remaining_distance_m`).
3. **Timestamps:** **ISO 8601 with explicit timezone** (e.g., `2026-12-30T10:30:00+05:30` or `2026-12-30T05:00:00Z`).
4. **Identifiers:** Stable lowercase/slug string IDs (`node_001`, `seg_001`, `fac_phc_01`, `lmk_temple_01`).
5. **Provenance:** Every geospatial or condition record distinguishes `observed`, `simulated`, `ai_inferred`, `verified`, `synthetic`, and `unknown`.
6. **Missing vs. Verified:** Missing measurements remain `null` or `unknown` and are never treated as verified.
7. **Confirmed Closure vs. Uncertain Observation:** `is_closed_confirmed: true` is reserved strictly for confirmed closures. Uncertain/unverified observations keep `is_closed_confirmed: false`.
8. **Route Geometry:** Valid GeoJSON `LineString` (or `Feature` wrapping `LineString`).
9. **Simulation Isolation:** Simulation responses always carry `provenance: "simulated"` / `is_simulated: true` and are never merged into live road-network state.
10. **Proposed Enums:**
    - `vehicle`: `ambulance`, `car`, `two_wheeler`, `fire_truck`
    - `scenario`: `normal`, `heavy_rain`, `waterlogging`, `custom_closure`
    - `condition`: `normal`, `potholes`, `damaged`, `muddy`, `waterlogging`, `obstruction`, `unknown`

> *Note: All coordinates and village names below are illustrative synthetic placeholders for schema demonstration only.*

---

## 1. Road Node

```json
{
  "node_id": "node_001",
  "geometry": {
    "type": "Point",
    "coordinates": [80.9462, 26.8467]
  },
  "node_type": "intersection",
  "name": "Main Crossing (Synthetic)",
  "provenance": "synthetic",
  "verification_status": "unverified",
  "updated_at": "2026-12-30T10:00:00+05:30"
}
```

## 2. Road Segment

```json
{
  "segment_id": "seg_001",
  "from_node_id": "node_001",
  "to_node_id": "node_002",
  "bidirectional": true,
  "geometry": {
    "type": "LineString",
    "coordinates": [
      [80.9462, 26.8467],
      [80.9478, 26.8473],
      [80.9495, 26.8479]
    ]
  },
  "length_m": 354.2,
  "width_m": 4.2,
  "surface": "paved",
  "condition": "potholes",
  "is_closed_confirmed": false,
  "provenance": "observed",
  "verification_status": "community_reported",
  "confidence": 0.78,
  "observed_at": "2026-12-30T09:15:00+05:30",
  "updated_at": "2026-12-30T09:20:00+05:30"
}
```

## 3. Village Network

```json
{
  "network_id": "pilot_village_synthetic_v1",
  "name": "Pilot Village Demonstration Network (Synthetic)",
  "crs": "EPSG:4326",
  "provenance": "synthetic",
  "generated_at": "2026-12-30T10:00:00+05:30",
  "nodes": [
    {
      "node_id": "node_001",
      "geometry": { "type": "Point", "coordinates": [80.9462, 26.8467] },
      "node_type": "intersection",
      "name": "Main Crossing",
      "provenance": "synthetic",
      "verification_status": "unverified",
      "updated_at": "2026-12-30T10:00:00+05:30"
    },
    {
      "node_id": "node_002",
      "geometry": { "type": "Point", "coordinates": [80.9495, 26.8479] },
      "node_type": "facility",
      "name": "Primary Health Centre Junction",
      "provenance": "synthetic",
      "verification_status": "unverified",
      "updated_at": "2026-12-30T10:00:00+05:30"
    }
  ],
  "segments": {
    "type": "FeatureCollection",
    "features": [
      {
        "type": "Feature",
        "id": "seg_001",
        "geometry": {
          "type": "LineString",
          "coordinates": [
            [80.9462, 26.8467],
            [80.9495, 26.8479]
          ]
        },
        "properties": {
          "segment_id": "seg_001",
          "from_node_id": "node_001",
          "to_node_id": "node_002",
          "bidirectional": true,
          "length_m": 354.2,
          "width_m": null,
          "surface": null,
          "condition": "unknown",
          "is_closed_confirmed": false,
          "provenance": "synthetic",
          "verification_status": "unverified",
          "confidence": null,
          "observed_at": null,
          "updated_at": "2026-12-30T10:00:00+05:30"
        }
      }
    ]
  }
}
```

## 4. Landmark

```json
{
  "landmark_id": "lmk_001",
  "name": "Village Chaupal (Synthetic)",
  "category": "community_landmark",
  "node_id": "node_001",
  "geometry": {
    "type": "Point",
    "coordinates": [80.9461, 26.8468]
  },
  "provenance": "synthetic",
  "verification_status": "unverified",
  "updated_at": "2026-12-30T10:00:00+05:30"
}
```

## 5. Essential Facility

```json
{
  "facility_id": "fac_phc_01",
  "name": "Primary Health Centre (Synthetic)",
  "category": "health_centre",
  "priority": "emergency",
  "node_id": "node_002",
  "geometry": {
    "type": "Point",
    "coordinates": [80.9495, 26.8479]
  },
  "is_operational": true,
  "provenance": "synthetic",
  "verification_status": "verified",
  "updated_at": "2026-12-30T10:00:00+05:30"
}
```

## 6. Vehicle Suitability Assessment (from Member 3)

```json
{
  "segment_id": "seg_004",
  "vehicle": "ambulance",
  "passability": "impassable",
  "condition": "waterlogging",
  "restriction_codes": [
    "standing_water_detected",
    "obscured_road_surface"
  ],
  "explanation": "Recent image evidence shows standing water across the carriageway; passability for ambulance is not supported.",
  "provenance": "ai_inferred",
  "verification_status": "pending_review",
  "confidence": 0.84,
  "evidence_timestamp": "2026-12-30T08:45:00+05:30",
  "freshness_status": "fresh"
}
```

## 7. Route Calculation Request

```json
{
  "origin": {
    "type": "Point",
    "coordinates": [80.9440, 26.8452]
  },
  "destination": {
    "type": "Point",
    "coordinates": [80.9495, 26.8479]
  },
  "vehicle": "ambulance",
  "scenario": "heavy_rain",
  "max_alternatives": 2,
  "avoid_segment_ids": [],
  "requested_at": "2026-12-30T10:30:00+05:30"
}
```

## 8. Route Calculation Response

```json
{
  "status": "route_found",
  "vehicle": "ambulance",
  "scenario": "heavy_rain",
  "is_simulated": true,
  "origin_snap": {
    "segment_id": "seg_000",
    "snapped_point": {
      "type": "Point",
      "coordinates": [80.9442, 26.8453]
    },
    "distance_m": 22.8,
    "fraction_along_segment": 0.15
  },
  "destination_snap": {
    "segment_id": "seg_002",
    "snapped_point": {
      "type": "Point",
      "coordinates": [80.9495, 26.8479]
    },
    "distance_m": 0.0,
    "fraction_along_segment": 1.0
  },
  "segment_ids": ["seg_000", "seg_005", "seg_002"],
  "geometry": {
    "type": "LineString",
    "coordinates": [
      [80.9442, 26.8453],
      [80.9462, 26.8467],
      [80.9481, 26.8484],
      [80.9495, 26.8479]
    ]
  },
  "total_distance_m": 782.6,
  "cost_score": 845.0,
  "alternatives": [
    {
      "route_id": "alt_001",
      "rank": 1,
      "segment_ids": ["seg_000", "seg_006", "seg_007", "seg_002"],
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [80.9442, 26.8453],
          [80.9455, 26.8446],
          [80.9489, 26.8458],
          [80.9495, 26.8479]
        ]
      },
      "total_distance_m": 941.4,
      "cost_score": 1120.5,
      "condition_summary": {
        "normal": 2,
        "potholes": 1,
        "unknown": 1
      },
      "uncertainty_flags": [
        "contains_unverified_segment:seg_007"
      ],
      "similarity_ratio": 0.28,
      "explanation": "Longer southern bypass avoiding simulated waterlogging on seg_004."
    }
  ],
  "condition_summary": {
    "normal": 2,
    "potholes": 1
  },
  "uncertainty_flags": [],
  "computed_at": "2026-12-30T10:30:01+05:30"
}
```

## 9. Alternative Route

```json
{
  "route_id": "alt_001",
  "rank": 1,
  "segment_ids": ["seg_000", "seg_006", "seg_007", "seg_002"],
  "geometry": {
    "type": "LineString",
    "coordinates": [
      [80.9442, 26.8453],
      [80.9455, 26.8446],
      [80.9489, 26.8458],
      [80.9495, 26.8479]
    ]
  },
  "total_distance_m": 941.4,
  "cost_score": 1120.5,
  "condition_summary": {
    "normal": 2,
    "potholes": 1,
    "unknown": 1
  },
  "uncertainty_flags": [
    "contains_unverified_segment:seg_007"
  ],
  "similarity_ratio": 0.28,
  "explanation": "Longer southern bypass avoiding simulated waterlogging on seg_004."
}
```

## 10. Simulation Request

```json
{
  "scenario": "waterlogging",
  "vehicle": "ambulance",
  "affected_segment_ids": ["seg_004", "seg_008"],
  "custom_closed_segment_ids": ["seg_009"],
  "parameters": {
    "label": "Low-lying east culvert demonstration scenario"
  },
  "requested_at": "2026-12-30T10:35:00+05:30"
}
```

## 11. Simulation Response

```json
{
  "simulation_id": "sim_20261230_001",
  "scenario": "waterlogging",
  "vehicle": "ambulance",
  "provenance": "simulated",
  "affected_segment_ids": ["seg_004", "seg_008"],
  "closed_segment_ids": ["seg_004", "seg_009"],
  "connected_component_count": 2,
  "isolated_node_ids": ["node_011", "node_012"],
  "unreachable_facility_ids": ["fac_school_01"],
  "summary": {
    "baseline_component_count": 1,
    "newly_isolated_node_count": 2,
    "note": "Simulation overlay only; live road network data was not modified."
  },
  "simulated_at": "2026-12-30T10:35:01+05:30"
}
```

## 12. Bottleneck Analysis Result

```json
{
  "scenario": "normal",
  "is_simulated": false,
  "connected_component_count": 1,
  "critical_segment_ids": ["seg_003", "seg_009"],
  "critical_node_ids": ["node_004"],
  "isolated_facility_ids": [],
  "vulnerability_notes": {
    "seg_003": "Bridge segment whose removal disconnects eastern hamlet nodes.",
    "seg_009": "Single access link to shelter facility."
  },
  "computed_at": "2026-12-30T10:40:00+05:30"
}
```

## 13. Handover Point Result

```json
{
  "found": true,
  "node_id": "node_008",
  "segment_id": "seg_008",
  "location": {
    "type": "Point",
    "coordinates": [80.9512, 26.8490]
  },
  "primary_vehicle": "ambulance",
  "suggested_secondary_vehicle": "two_wheeler",
  "remaining_distance_m": 285.4,
  "reason": "Direct ambulance access ends before confirmed closure on seg_009; handover at node_008 minimises remaining distance.",
  "is_simulated": true,
  "computed_at": "2026-12-30T10:42:00+05:30"
}
```

## 14. No-Supported-Route Response

```json
{
  "status": "no_supported_route",
  "vehicle": "fire_truck",
  "scenario": "custom_closure",
  "is_simulated": true,
  "reason_code": "confirmed_closures",
  "message": "No supported route exists for fire_truck under the active confirmed closures. Check handover point availability.",
  "blocking_segment_ids": ["seg_003", "seg_009"],
  "handover_point_available": true,
  "computed_at": "2026-12-30T10:45:00+05:30"
}
```
