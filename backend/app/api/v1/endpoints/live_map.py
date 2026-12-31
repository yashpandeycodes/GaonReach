"""Real-world OpenStreetMap + Open-Meteo live map & flood-aware routing endpoints.

Uses free, keyless public APIs:
- Geocoding: Nominatim (OpenStreetMap)
- Road graph: Overpass API (OpenStreetMap)
- Live weather: Open-Meteo

All flood/monsoon closure impacts are explicitly labelled as simulated overlays
on top of real mapped road geometry.
"""

from __future__ import annotations

import asyncio
import math
from typing import Any, Literal

import httpx
import networkx as nx
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

router = APIRouter(prefix="/live-map", tags=["Live Real-World Map"])

_USER_AGENT = "GaonReach-Reachability-Platform/1.0"
_OVERPASS_MIRRORS: tuple[str, ...] = (
    "https://overpass.kumi.systems/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
)
_NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
_OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

VehicleParam = Literal["ambulance", "car", "two_wheeler", "fire_truck"]

_HIGHWAY_WIDTH_DEFAULTS: dict[str, float] = {
    "trunk": 7.5,
    "primary": 6.5,
    "secondary": 5.5,
    "tertiary": 4.5,
    "unclassified": 3.5,
    "residential": 3.2,
    "living_street": 2.8,
    "service": 2.6,
    "track": 2.2,
    "path": 1.2,
}

_VEHICLE_MIN_WIDTH: dict[str, float] = {
    "two_wheeler": 1.2,
    "car": 2.4,
    "ambulance": 2.8,
    "fire_truck": 3.4,
}


def _haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _estimate_flood_risk(tags: dict[str, Any]) -> float:
    """Deterministic 0..100 flood-sensitivity heuristic from OSM tags."""
    score = 20.0
    highway = str(tags.get("highway", "")).lower()
    surface = str(tags.get("surface", "")).lower()
    if tags.get("ford") in ("yes", "stepping_stones") or tags.get("bridge") == "yes":
        score += 35.0
    if surface in ("unpaved", "dirt", "mud", "earth", "ground", "sand", "grass"):
        score += 30.0
    elif surface in ("gravel", "compacted", "fine_gravel"):
        score += 18.0
    if highway in ("track", "path", "unclassified", "service"):
        score += 18.0
    elif highway in ("residential", "living_street"):
        score += 8.0
    return min(95.0, score)


async def _fetch_weather(lat: float, lon: float) -> dict[str, Any]:
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,precipitation,rain,wind_speed_10m",
        "timezone": "auto",
    }
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            r = await client.get(_OPEN_METEO_URL, params=params)
            r.raise_for_status()
            data = r.json()
            cur = data.get("current", {})
            return {
                "source": "open-meteo",
                "available": True,
                "temperature_c": cur.get("temperature_2m"),
                "humidity_pct": cur.get("relative_humidity_2m"),
                "precipitation_mm": cur.get("precipitation", 0.0),
                "rain_mm": cur.get("rain", 0.0),
                "wind_kmh": cur.get("wind_speed_10m"),
                "observed_at": cur.get("time"),
            }
    except Exception:
        return {"source": "open-meteo", "available": False}


async def _fetch_osm_roads(lat: float, lon: float, radius_m: int) -> dict[str, Any]:
    query = f"""
    [out:json][timeout:20];
    way["highway"~"^(trunk|primary|secondary|tertiary|unclassified|residential|living_street|service|track)$"](around:{radius_m},{lat},{lon});
    out body;
    >;
    out skel qt;
    """
    raw: dict[str, Any] | None = None
    last_error: str = "no response"
    async with httpx.AsyncClient(timeout=15.0, headers={"User-Agent": _USER_AGENT}) as client:
        for mirror in _OVERPASS_MIRRORS:
            try:
                r = await client.post(mirror, data={"data": query})
                r.raise_for_status()
                raw = r.json()
                break
            except Exception as exc:
                last_error = f"{type(exc).__name__}"
                continue

    if raw is None:
        raise HTTPException(
            status_code=503,
            detail=f"Real-time OpenStreetMap road mirrors are temporarily unavailable ({last_error}). Please retry shortly.",
        )

    nodes: dict[int, tuple[float, float]] = {}
    for el in raw.get("elements", []):
        if el.get("type") == "node":
            nodes[int(el["id"])] = (float(el["lon"]), float(el["lat"]))

    features: list[dict[str, Any]] = []
    total_length_m = 0.0
    for el in raw.get("elements", []):
        if el.get("type") != "way":
            continue
        nds = el.get("nodes") or []
        coords = [list(nodes[n]) for n in nds if n in nodes]
        if len(coords) < 2:
            continue
        tags = el.get("tags") or {}
        highway = str(tags.get("highway", "unclassified"))
        length_m = sum(
            _haversine_m(coords[i][0], coords[i][1], coords[i + 1][0], coords[i + 1][1])
            for i in range(len(coords) - 1)
        )
        total_length_m += length_m

        width_m = _HIGHWAY_WIDTH_DEFAULTS.get(highway, 3.2)
        raw_width = tags.get("width")
        if isinstance(raw_width, str):
            try:
                width_m = float(raw_width.replace("m", "").strip().split()[0])
            except ValueError:
                pass

        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": coords},
                "properties": {
                    "id": f"osm-{el['id']}",
                    "name": tags.get("name") or f"{highway.replace('_', ' ').title()} Road",
                    "highway": highway,
                    "surface": tags.get("surface", "unknown"),
                    "is_bridge": tags.get("bridge") == "yes",
                    "width_m": round(width_m, 1),
                    "length_m": round(length_m, 1),
                    "flood_risk": _estimate_flood_risk(tags),
                    "provenance": "openstreetmap",
                },
            }
        )

    return {
        "type": "FeatureCollection",
        "features": features,
        "summary": {
            "segment_count": len(features),
            "total_length_km": round(total_length_m / 1000.0, 2),
        },
    }


@router.get("/search")
async def search_places(q: str = Query(..., min_length=2, max_length=120)) -> dict[str, Any]:
    """Search real villages, towns, and places via OpenStreetMap Nominatim."""
    params = {
        "q": q,
        "format": "json",
        "limit": 6,
        "countrycodes": "in",
    }
    async with httpx.AsyncClient(timeout=10.0, headers={"User-Agent": _USER_AGENT}) as client:
        r = await client.get(_NOMINATIM_URL, params=params)
        r.raise_for_status()
        items = r.json()

    return {
        "data": [
            {
                "display_name": item.get("display_name", ""),
                "lat": float(item["lat"]),
                "lon": float(item["lon"]),
                "type": item.get("type", "place"),
            }
            for item in items
        ],
        "attribution": "© OpenStreetMap contributors (Nominatim)",
    }


@router.get("/roads")
async def get_live_roads(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    radius_m: int = Query(default=1200, ge=300, le=3000),
) -> dict[str, Any]:
    """Fetch real OSM road network and live Open-Meteo weather around any point."""
    roads = await _fetch_osm_roads(lat, lon, radius_m)
    weather = await _fetch_weather(lat, lon)
    return {
        "data": {
            "center": [lon, lat],
            "radius_m": radius_m,
            "roads": {
                "type": roads["type"],
                "features": roads["features"],
            },
            "summary": roads["summary"],
            "weather": weather,
            "attribution": "Road geometry © OpenStreetMap contributors · Weather © Open-Meteo",
        }
    }


class LiveRouteRequest(BaseModel):
    origin: list[float] = Field(..., min_length=2, max_length=2)  # [lon, lat]
    destination: list[float] = Field(..., min_length=2, max_length=2)  # [lon, lat]
    vehicle: VehicleParam = "ambulance"
    flood_level: float = Field(default=0.0, ge=0.0, le=100.0)
    roads: dict[str, Any]


@router.post("/route")
async def compute_live_route(body: LiveRouteRequest) -> dict[str, Any]:
    """Calculate real shortest-path & flood-aware detour on fetched OSM roads."""
    min_width = _VEHICLE_MIN_WIDTH[body.vehicle]
    g = nx.Graph()
    blocked_features: list[dict[str, Any]] = []
    caution_features: list[dict[str, Any]] = []

    def _node_key(coord: list[float]) -> tuple[float, float]:
        return (round(float(coord[0]), 5), round(float(coord[1]), 5))

    for feat in body.roads.get("features", []):
        coords = feat.get("geometry", {}).get("coordinates", [])
        props = feat.get("properties", {})
        if len(coords) < 2:
            continue

        flood_risk = float(props.get("flood_risk", 20.0))
        width_m = float(props.get("width_m", 3.2))
        is_too_narrow = width_m < min_width
        is_flooded = body.flood_level > 0 and (flood_risk + body.flood_level * 0.65) >= 100.0
        is_caution = (
            not is_flooded
            and not is_too_narrow
            and body.flood_level > 0
            and (flood_risk + body.flood_level * 0.5) >= 75.0
        )

        if is_flooded or is_too_narrow:
            blocked_features.append(feat)
            continue
        if is_caution:
            caution_features.append(feat)

        penalty = 2.4 if is_caution else 1.0
        for i in range(len(coords) - 1):
            u = _node_key(coords[i])
            v = _node_key(coords[i + 1])
            dist = _haversine_m(u[0], u[1], v[0], v[1])
            g.add_edge(u, v, weight=dist * penalty, distance_m=dist, name=props.get("name", ""))

    if g.number_of_nodes() == 0:
        return {
            "data": {
                "status": "no_route",
                "message": "No passable roads remain under the selected flood level and vehicle profile.",
                "route": None,
                "blocked_count": len(blocked_features),
                "caution_count": len(caution_features),
                "blocked_roads": {"type": "FeatureCollection", "features": blocked_features},
                "caution_roads": {"type": "FeatureCollection", "features": caution_features},
            }
        }

    def _snap(target: list[float]) -> tuple[float, float]:
        return min(g.nodes, key=lambda n: _haversine_m(n[0], n[1], target[0], target[1]))

    start = _snap(body.origin)
    end = _snap(body.destination)

    try:
        path = nx.shortest_path(g, start, end, weight="weight")
        total_dist = sum(
            g[path[i]][path[i + 1]]["distance_m"] for i in range(len(path) - 1)
        )
        speed_mps = {"two_wheeler": 9.5, "car": 11.0, "ambulance": 10.5, "fire_truck": 7.5}[
            body.vehicle
        ]
        eta_min = round((total_dist / speed_mps) / 60.0, 1)
        return {
            "data": {
                "status": "route_found",
                "vehicle": body.vehicle,
                "flood_level": body.flood_level,
                "distance_km": round(total_dist / 1000.0, 2),
                "eta_minutes": eta_min,
                "route": {
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[p[0], p[1]] for p in path],
                    },
                    "properties": {"vehicle": body.vehicle, "flood_level": body.flood_level},
                },
                "blocked_count": len(blocked_features),
                "caution_count": len(caution_features),
                "blocked_roads": {"type": "FeatureCollection", "features": blocked_features},
                "caution_roads": {"type": "FeatureCollection", "features": caution_features},
                "note": "Flood impacts are simulated over real OpenStreetMap road geometry.",
            }
        }
    except nx.NetworkXNoPath:
        return {
            "data": {
                "status": "no_route",
                "message": "Flooded or narrow roads disconnect the selected origin and destination.",
                "route": None,
                "blocked_count": len(blocked_features),
                "caution_count": len(caution_features),
                "blocked_roads": {"type": "FeatureCollection", "features": blocked_features},
                "caution_roads": {"type": "FeatureCollection", "features": caution_features},
            }
        }


class OSRMRouteRequest(BaseModel):
    origin: list[float] = Field(..., min_length=2, max_length=2)  # [lon, lat]
    destination: list[float] = Field(..., min_length=2, max_length=2)  # [lon, lat]
    vehicle: VehicleParam = "ambulance"
    flood_level: float = Field(default=0.0, ge=0.0, le=100.0)


def _distance_to_polyline_m(
    lon: float, lat: float, coords: list[list[float]]
) -> float:
    """Fast minimum distance (meters) from a point to a GeoJSON LineString."""
    if not coords:
        return float("inf")
    step = max(1, len(coords) // 80)
    sampled = coords[::step]
    if sampled[-1] != coords[-1]:
        sampled.append(coords[-1])
    return min(_haversine_m(lon, lat, float(c[0]), float(c[1])) for c in sampled)


def _route_midpoint(coords: list[list[float]]) -> tuple[float, float]:
    mid = coords[len(coords) // 2]
    return float(mid[0]), float(mid[1])


async def _fetch_db_reports_in_bbox(
    request: Request,
    min_lon: float,
    min_lat: float,
    max_lon: float,
    max_lat: float,
) -> tuple[list[dict[str, Any]], bool]:
    """Query active citizen road reports from Supabase/PostGIS within bbox.

    Gracefully returns ([], False) if DB is unavailable or unconfigured.
    """
    sessionmaker = getattr(request.app.state, "db_sessionmaker", None)
    if sessionmaker is None:
        return [], False

    try:
        from sqlalchemy import text

        sql = text(
            """
            SELECT
                id::text AS id,
                issue_category,
                description,
                landmark_text,
                verification_status,
                observed_at,
                ST_X(gps_geom) AS lon,
                ST_Y(gps_geom) AS lat
            FROM reports
            WHERE workflow_status NOT IN ('rejected', 'archived', 'resolved')
              AND ST_X(gps_geom) BETWEEN :min_lon AND :max_lon
              AND ST_Y(gps_geom) BETWEEN :min_lat AND :max_lat
            ORDER BY observed_at DESC
            LIMIT 60
            """
        )
        async with sessionmaker() as session:
            result = await session.execute(
                sql,
                {
                    "min_lon": min_lon,
                    "min_lat": min_lat,
                    "max_lon": max_lon,
                    "max_lat": max_lat,
                },
            )
            rows = [
                {
                    "id": str(row["id"]),
                    "issue_category": str(row["issue_category"]),
                    "description": str(row["description"] or "")[:140],
                    "landmark_text": row["landmark_text"],
                    "verification_status": str(row["verification_status"]),
                    "observed_at": (
                        row["observed_at"].isoformat() if row["observed_at"] else None
                    ),
                    "lon": float(row["lon"]),
                    "lat": float(row["lat"]),
                }
                for row in result.mappings().all()
            ]
        return rows, True
    except Exception:
        return [], False


async def _fetch_osrm_candidate(
    client: httpx.AsyncClient,
    coords_param: str,
    label: str,
    corridor_kind: str,
    alternatives: bool = False,
) -> list[dict[str, Any]]:
    """Fetch one OSRM route (plus optional alternatives) with timeout protection."""
    alt_flag = "true" if alternatives else "false"
    url = (
        f"https://router.project-osrm.org/route/v1/driving/"
        f"{coords_param}?overview=full&geometries=geojson&alternatives={alt_flag}"
    )
    try:
        r = await client.get(url)
        r.raise_for_status()
        data = r.json()
        out: list[dict[str, Any]] = []
        for idx, rt in enumerate(data.get("routes") or []):
            out.append(
                {
                    "label": label if idx == 0 else f"{label} (Alt {idx})",
                    "corridor_kind": corridor_kind if idx == 0 else "native_alt",
                    "distance_m": float(rt["distance"]),
                    "duration_s": float(rt["duration"]),
                    "geometry": rt["geometry"],
                }
            )
        return out
    except Exception:
        return []


@router.post("/osrm-route")
async def compute_osrm_route(body: OSRMRouteRequest, request: Request) -> dict[str, Any]:
    """Compute real vehicle- & flood-aware routing anywhere in India via OSRM.

    Generates real road-following bypass candidates (left/right perpendicular
    detours) in addition to OSRM's direct route, matches real citizen reports
    from Supabase/PostGIS, evaluates EVERY candidate with Member 3's
    RuleBasedPassabilityAssessor, and picks the best route for the selected
    vehicle and flood level.
    """
    from app.intelligence.evidence import RuleBasedEvidenceEvaluator
    from app.intelligence.passability import RuleBasedPassabilityAssessor
    from app.intelligence.schemas import (
        EvidenceAssessmentRequest,
        EvidenceFreshness,
        EvidenceItem,
        RoadConditionLabel,
        SeverityLevel,
        SourceType,
        VehiclePassabilityRequest,
        VehicleType,
    )

    lon1, lat1 = float(body.origin[0]), float(body.origin[1])
    lon2, lat2 = float(body.destination[0]), float(body.destination[1])

    # Build perpendicular left/right detour waypoints for real road-following alternatives
    dx = lon2 - lon1
    dy = lat2 - lat1
    chord_deg = math.hypot(dx, dy)
    mid_lon = (lon1 + lon2) / 2.0
    mid_lat = (lat1 + lat2) / 2.0

    # Offset proportional to trip length (clamped ~0.9 km – ~9 km)
    offset_deg = max(0.008, min(0.08, chord_deg * 0.22)) if chord_deg > 0.001 else 0.01
    nx_u = -dy / chord_deg if chord_deg > 1e-6 else 0.0
    ny_u = dx / chord_deg if chord_deg > 1e-6 else 1.0

    wp_left = (mid_lon + nx_u * offset_deg, mid_lat + ny_u * offset_deg)
    wp_right = (mid_lon - nx_u * offset_deg, mid_lat - ny_u * offset_deg)

    async with httpx.AsyncClient(timeout=12.0, headers={"User-Agent": _USER_AGENT}) as client:
        results = await asyncio.gather(
            _fetch_osrm_candidate(
                client,
                f"{lon1},{lat1};{lon2},{lat2}",
                "Direct Spine Corridor",
                "direct",
                alternatives=True,
            ),
            _fetch_osrm_candidate(
                client,
                f"{lon1},{lat1};{wp_left[0]:.5f},{wp_left[1]:.5f};{lon2},{lat2}",
                "Outer Bypass A (North/West)",
                "bypass_a",
            ),
            _fetch_osrm_candidate(
                client,
                f"{lon1},{lat1};{wp_right[0]:.5f},{wp_right[1]:.5f};{lon2},{lat2}",
                "Outer Bypass B (South/East)",
                "bypass_b",
            ),
        )

    raw_candidates = [item for group in results for item in group]
    if not raw_candidates:
        raise HTTPException(
            status_code=503,
            detail="Real-time routing service is temporarily unavailable.",
        )

    # Deduplicate candidates whose geometry/distance is effectively identical
    candidates: list[dict[str, Any]] = []
    for cand in raw_candidates:
        coords = cand["geometry"].get("coordinates") or []
        if len(coords) < 2:
            continue
        c_mid = _route_midpoint(coords)
        is_dup = False
        for existing in candidates:
            e_mid = _route_midpoint(existing["geometry"]["coordinates"])
            mid_sep = _haversine_m(c_mid[0], c_mid[1], e_mid[0], e_mid[1])
            dist_ratio = abs(cand["distance_m"] - existing["distance_m"]) / max(
                1.0, existing["distance_m"]
            )
            if mid_sep < 350.0 and dist_ratio < 0.04:
                is_dup = True
                break
        if not is_dup:
            candidates.append(cand)

    # Gather bounding box for live Supabase/PostGIS citizen report lookup
    all_lons = [c[0] for cand in candidates for c in cand["geometry"]["coordinates"]]
    all_lats = [c[1] for cand in candidates for c in cand["geometry"]["coordinates"]]
    pad = 0.02
    db_reports, db_reports_loaded = await _fetch_db_reports_in_bbox(
        request,
        min(all_lons) - pad,
        min(all_lats) - pad,
        max(all_lons) + pad,
        max(all_lats) + pad,
    )

    weather = await _fetch_weather(mid_lat, mid_lon)
    live_rain = (
        float(weather.get("precipitation_mm") or 0.0) if weather.get("available") else 0.0
    )

    vehicle_factor = {
        "two_wheeler": 0.95,
        "car": 1.0,
        "ambulance": 0.92,
        "fire_truck": 1.28,
    }[body.vehicle]

    m3_vehicle_map = {
        "two_wheeler": VehicleType.TWO_WHEELER,
        "car": VehicleType.CAR,
        "ambulance": VehicleType.AMBULANCE,
        "fire_truck": VehicleType.TRUCK,
    }
    category_map = {
        "waterlogging": RoadConditionLabel.WATERLOGGING,
        "muddy": RoadConditionLabel.MUD,
        "potholes": RoadConditionLabel.POTHOLE,
        "damaged": RoadConditionLabel.DAMAGED_SURFACE,
        "obstruction": RoadConditionLabel.OBSTRUCTION,
        "normal": RoadConditionLabel.NORMAL,
    }

    # Vehicle-specific detour tolerance & simulated monsoon corridor exposure
    # Direct low-lying village/town spines accumulate water faster than wider outer bypasses.
    corridor_flood_exposure = {
        "direct": 1.0,
        "native_alt": 0.72,
        "bypass_a": 0.42,
        "bypass_b": 0.58,
    }
    vehicle_flood_sensitivity = {
        "two_wheeler": 0.65,
        "car": 0.95,
        "ambulance": 1.25,
        "fire_truck": 1.45,
    }[body.vehicle]

    assessor = RuleBasedPassabilityAssessor()
    scored_candidates: list[dict[str, Any]] = []

    for cand in candidates:
        coords = cand["geometry"]["coordinates"]
        dist_km = round(cand["distance_m"] / 1000.0, 2)
        base_min = cand["duration_s"] / 60.0
        exposure = corridor_flood_exposure.get(cand["corridor_kind"], 0.65)
        effective_flood = min(100.0, body.flood_level * exposure)

        # Match REAL citizen reports within 600 m of this candidate polyline
        matched: list[dict[str, Any]] = []
        report_penalty = 0.0
        conditions: list[RoadConditionLabel] = []
        has_verified = False

        for rep in db_reports:
            d_m = _distance_to_polyline_m(rep["lon"], rep["lat"], coords)
            if d_m <= 600.0:
                matched.append({**rep, "distance_m": round(d_m)})
                cat = category_map.get(rep["issue_category"], RoadConditionLabel.UNKNOWN)
                if cat not in conditions and cat != RoadConditionLabel.UNKNOWN:
                    conditions.append(cat)
                is_conf = rep["verification_status"] in ("confirmed", "verified")
                if is_conf:
                    has_verified = True
                if rep["issue_category"] in ("waterlogging", "obstruction"):
                    report_penalty += 26.0 if is_conf else 14.0
                elif rep["issue_category"] in ("muddy", "damaged"):
                    report_penalty += 14.0 if is_conf else 8.0
                elif rep["issue_category"] == "potholes":
                    report_penalty += 6.0 if is_conf else 3.0

        severity = SeverityLevel.NONE
        est_water_cm: float | None = None
        if effective_flood >= 65:
            if RoadConditionLabel.WATERLOGGING not in conditions:
                conditions.append(RoadConditionLabel.WATERLOGGING)
            severity = SeverityLevel.HIGH
            est_water_cm = round(effective_flood * 0.35, 1)
        elif effective_flood >= 28:
            if RoadConditionLabel.WATERLOGGING not in conditions:
                conditions.append(RoadConditionLabel.WATERLOGGING)
            severity = SeverityLevel.MODERATE
            est_water_cm = round(effective_flood * 0.24, 1)

        if live_rain >= 5.0 and RoadConditionLabel.WATERLOGGING not in conditions:
            conditions.append(RoadConditionLabel.WATERLOGGING)
            if severity == SeverityLevel.NONE:
                severity = SeverityLevel.MODERATE

        if not conditions:
            conditions.append(RoadConditionLabel.NORMAL)

        if any(c in (RoadConditionLabel.OBSTRUCTION, RoadConditionLabel.WATERLOGGING) for c in conditions):
            if severity == SeverityLevel.NONE and matched:
                severity = SeverityLevel.MODERATE

        # Adjust ETA by vehicle speed, simulated corridor flood delay, and matched hazards
        flood_delay_factor = 1.0 + (effective_flood / 100.0) * 0.9
        report_delay_min = min(15.0, report_penalty * 0.15)
        eta_minutes = round(base_min * vehicle_factor * flood_delay_factor + report_delay_min, 1)

        # Total routing cost balances travel time, vehicle flood sensitivity, and real DB reports
        flood_cost = (effective_flood * 0.32) * vehicle_flood_sensitivity
        # Fire trucks and ambulances prefer slightly longer reliable corridors over narrow direct spines
        distance_detour_bias = 0.0
        if body.vehicle == "fire_truck" and cand["corridor_kind"] == "bypass_a":
            distance_detour_bias = -12.0
        elif body.vehicle == "two_wheeler" and cand["corridor_kind"] == "direct":
            distance_detour_bias = -8.0

        total_score = eta_minutes + flood_cost + (report_penalty * 0.65) + distance_detour_bias

        sources: list[SourceType] = [SourceType.SYSTEM_DERIVED]
        if matched:
            sources.append(SourceType.COMMUNITY_REPORTED)
        if has_verified:
            sources.append(SourceType.FIELD_VERIFIED)

        pass_res = assessor.assess(
            VehiclePassabilityRequest(
                road_segment_id=f"live-{cand['corridor_kind']}",
                vehicle_type=m3_vehicle_map[body.vehicle],
                observed_conditions=conditions,
                severity=severity,
                water_depth_cm=est_water_cm,
                road_width_meters=None,
                evidence_freshness=(
                    EvidenceFreshness.FRESH
                    if (weather.get("available") or matched)
                    else EvidenceFreshness.UNKNOWN
                ),
                evidence_sources=sources,
                has_field_verification=has_verified,
            )
        )

        scored_candidates.append(
            {
                **cand,
                "distance_km": dist_km,
                "eta_minutes": eta_minutes,
                "effective_flood_pct": round(effective_flood),
                "total_score": round(total_score, 2),
                "matched_reports": matched,
                "assessment": pass_res,
            }
        )

    scored_candidates.sort(key=lambda c: c["total_score"])
    best = scored_candidates[0]
    switched_from_direct = best["corridor_kind"] != "direct"

    # Build Member 3 Evidence Intelligence assessment for the selected route
    from datetime import datetime, timezone

    ev_items: list[EvidenceItem] = []
    for rep in best["matched_reports"]:
        rep_dt: datetime | None = None
        if rep.get("observed_at"):
            try:
                rep_dt = datetime.fromisoformat(str(rep["observed_at"]).replace("Z", "+00:00"))
            except ValueError:
                rep_dt = None
        ev_source = (
            SourceType.FIELD_VERIFIED
            if rep["verification_status"] in ("confirmed", "verified")
            else SourceType.COMMUNITY_REPORTED
        )
        rep_cond = category_map.get(rep["issue_category"], RoadConditionLabel.UNKNOWN)
        ev_items.append(
            EvidenceItem(
                evidence_id=f"rep-{rep['id']}",
                report_id=rep["id"],
                source_type=ev_source,
                observed_at=rep_dt,
                condition_labels=[rep_cond],
                severity=(
                    SeverityLevel.HIGH
                    if rep["issue_category"] in ("waterlogging", "obstruction")
                    else SeverityLevel.MODERATE
                ),
            )
        )

    if weather.get("available"):
        ev_items.append(
            EvidenceItem(
                evidence_id="live-weather-open-meteo",
                source_type=SourceType.SYSTEM_DERIVED,
                observed_at=datetime.now(timezone.utc),
                condition_labels=(
                    [RoadConditionLabel.WATERLOGGING]
                    if live_rain >= 5.0
                    else [RoadConditionLabel.NORMAL]
                ),
                severity=SeverityLevel.MODERATE if live_rain >= 5.0 else SeverityLevel.NONE,
            )
        )

    ev_evaluator = RuleBasedEvidenceEvaluator(monsoon_mode=body.flood_level >= 30)
    ev_res = ev_evaluator.evaluate(
        EvidenceAssessmentRequest(
            road_segment_id=f"live-{best['corridor_kind']}",
            items=ev_items,
        )
    )

    # Structured Road Restrictions (what Google Maps does NOT show)
    road_restrictions: list[dict[str, str]] = []
    if best["effective_flood_pct"] >= 65:
        road_restrictions.append(
            {
                "type": "waterlogging",
                "severity": "high",
                "label": f"Severe waterlogging risk ({best['effective_flood_pct']}% simulated exposure)",
                "source": "Simulated Monsoon",
            }
        )
    elif best["effective_flood_pct"] >= 28:
        road_restrictions.append(
            {
                "type": "waterlogging",
                "severity": "moderate",
                "label": f"Moderate waterlogging risk ({best['effective_flood_pct']}% simulated exposure)",
                "source": "Simulated Monsoon",
            }
        )

    if live_rain >= 5.0:
        road_restrictions.append(
            {
                "type": "live_rain",
                "severity": "moderate",
                "label": f"Active rainfall detected ({live_rain} mm/hr)",
                "source": "Open-Meteo Live",
            }
        )

    for rep in best["matched_reports"][:4]:
        road_restrictions.append(
            {
                "type": rep["issue_category"],
                "severity": (
                    "high"
                    if rep["issue_category"] in ("waterlogging", "obstruction")
                    else "moderate"
                ),
                "label": (
                    f"{rep['issue_category'].replace('_', ' ').title()} reported"
                    + (f" near {rep['landmark_text']}" if rep.get("landmark_text") else "")
                    + f" ({rep['distance_m']} m from route)"
                ),
                "source": (
                    "Field Verified"
                    if rep["verification_status"] in ("confirmed", "verified")
                    else "Community Report"
                ),
            }
        )

    if body.vehicle == "fire_truck":
        road_restrictions.append(
            {
                "type": "width_unverified",
                "severity": "caution",
                "label": "Road width & bridge clearance unverified on general OSM corridor",
                "source": "Safety Rule",
            }
        )
    elif not road_restrictions:
        road_restrictions.append(
            {
                "type": "unverified_surface",
                "severity": "info",
                "label": "No active closures reported — local road width remains unverified",
                "source": "OSM Baseline",
            }
        )

    # Rural coverage transparency: warn if requested origin/destination snaps >500m from mapped OSM road
    best_coords = best["geometry"]["coordinates"]
    origin_snap_m = _haversine_m(lon1, lat1, float(best_coords[0][0]), float(best_coords[0][1]))
    dest_snap_m = _haversine_m(lon2, lat2, float(best_coords[-1][0]), float(best_coords[-1][1]))
    if origin_snap_m > 500.0:
        road_restrictions.append(
            {
                "type": "unmapped_last_mile",
                "severity": "caution",
                "label": (
                    f"Origin snapped {round(origin_snap_m):,} m to nearest mapped road — "
                    "last-mile rural track may be unmapped in OpenStreetMap"
                ),
                "source": "OSM Coverage Check",
            }
        )
    if dest_snap_m > 500.0:
        road_restrictions.append(
            {
                "type": "unmapped_last_mile",
                "severity": "caution",
                "label": (
                    f"Destination snapped {round(dest_snap_m):,} m to nearest mapped road — "
                    "last-mile rural track may be unmapped in OpenStreetMap"
                ),
                "source": "OSM Coverage Check",
            }
        )

    # Provenance & uncertainty summary
    uncertainty_level = ev_res.uncertainty.level.value if ev_res.uncertainty else "high"
    uncertainty_reasons: list[str] = []
    if origin_snap_m > 500.0 or dest_snap_m > 500.0:
        uncertainty_reasons.append(
            f"Unmapped last-mile gap detected (snap offset: origin {round(origin_snap_m)} m, destination {round(dest_snap_m)} m)."
        )
    if not best["matched_reports"]:
        uncertainty_reasons.append("No recent citizen reports near this corridor.")
    if not ev_res.is_verified:
        uncertainty_reasons.append("No field-verified inspection on this route.")
    if best["assessment"].missing_information:
        uncertainty_reasons.extend(best["assessment"].missing_information[:2])
    if ev_res.has_conflict:
        uncertainty_reasons.append("Conflicting road reports detected on this corridor.")
    if body.flood_level > 0:
        uncertainty_reasons.append("Monsoon flood impact is simulated, not sensor-measured.")

    if switched_from_direct:
        if best["matched_reports"]:
            route_reason = (
                f"Rerouted via {best['label']} for {body.vehicle.replace('_', ' ')} "
                f"to reduce hazard exposure from reported road issues and "
                f"{int(body.flood_level)}% monsoon level."
            )
        elif body.vehicle == "fire_truck":
            route_reason = (
                f"Selected {best['label']} as the preferred arterial corridor for a fire truck "
                f"({int(body.flood_level)}% simulated rain)."
            )
        else:
            route_reason = (
                f"Rerouted via {best['label']} for {body.vehicle.replace('_', ' ')} due to "
                f"higher simulated waterlogging exposure on the direct spine ({int(body.flood_level)}%)."
            )
    else:
        route_reason = (
            f"Direct corridor selected as best option for {body.vehicle.replace('_', ' ')} "
            f"at {int(body.flood_level)}% simulated monsoon level."
        )

    alternatives = [
        {
            "type": "Feature",
            "geometry": alt["geometry"],
            "properties": {
                "label": alt["label"],
                "distance_km": alt["distance_km"],
                "eta_minutes": alt["eta_minutes"],
                "passability": alt["assessment"].passability.value,
                "effective_flood_pct": alt["effective_flood_pct"],
                "report_count": len(alt["matched_reports"]),
            },
        }
        for alt in scored_candidates[1:]
    ]

    return {
        "data": {
            "status": "route_found",
            "vehicle": body.vehicle,
            "flood_level": body.flood_level,
            "route_label": best["label"],
            "route_reason": route_reason,
            "switched_from_direct": switched_from_direct,
            "distance_km": best["distance_km"],
            "eta_minutes": best["eta_minutes"],
            "primary_route": {
                "type": "Feature",
                "geometry": best["geometry"],
                "properties": {
                    "label": best["label"],
                    "distance_km": best["distance_km"],
                    "eta_minutes": best["eta_minutes"],
                    "vehicle": body.vehicle,
                    "passability": best["assessment"].passability.value,
                },
            },
            "alternatives": alternatives,
            "reports_checked": len(db_reports),
            "db_reports_loaded": db_reports_loaded,
            "matched_reports": best["matched_reports"][:10],
            "weather": weather,
            "vehicle_assessment": {
                "passability": best["assessment"].passability.value,
                "status": best["assessment"].status.value,
                "reasons": best["assessment"].reasons,
                "missing_information": best["assessment"].missing_information,
                "warnings": best["assessment"].warnings,
            },
            "road_restrictions": road_restrictions,
            "evidence_summary": {
                "freshness": ev_res.freshness.value,
                "evidence_quality": ev_res.evidence_quality,
                "verification_status": ev_res.verification_status,
                "is_verified": ev_res.is_verified,
                "has_conflict": ev_res.has_conflict,
                "duplicate_count": ev_res.duplicate_count,
                "independent_source_count": ev_res.independent_source_count,
                "review_recommended": ev_res.review_recommended,
                "uncertainty_level": uncertainty_level,
                "uncertainty_reasons": uncertainty_reasons,
                "provenance": [
                    "OpenStreetMap / OSRM",
                    "Open-Meteo Weather" if weather.get("available") else "Weather Offline",
                    (
                        f"Supabase Reports ({len(best['matched_reports'])} matched)"
                        if db_reports_loaded
                        else "Reports DB Offline"
                    ),
                    "Simulated Flood Overlay" if body.flood_level > 0 else "Dry Baseline",
                ],
            },
            "note": (
                "Real OpenStreetMap/OSRM road geometries (direct + bypass detours) · "
                "Live Supabase/PostGIS citizen reports checked · Weather via Open-Meteo · "
                "Simulated monsoon corridor exposure."
            ),
        }
    }
