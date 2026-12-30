"""Real-world OpenStreetMap + Open-Meteo live map & flood-aware routing endpoints.

Uses free, keyless public APIs:
- Geocoding: Nominatim (OpenStreetMap)
- Road graph: Overpass API (OpenStreetMap)
- Live weather: Open-Meteo

All flood/monsoon closure impacts are explicitly labelled as simulated overlays
on top of real mapped road geometry.
"""

from __future__ import annotations

import math
from typing import Any, Literal

import httpx
import networkx as nx
from fastapi import APIRouter, HTTPException, Query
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


@router.post("/osrm-route")
async def compute_osrm_route(body: OSRMRouteRequest) -> dict[str, Any]:
    """Compute real point-to-point road routing anywhere in India via OSRM,
    enriched with live Open-Meteo weather and Member 3's passability engine.
    """
    from app.intelligence.passability import RuleBasedPassabilityAssessor
    from app.intelligence.schemas import (
        EvidenceFreshness,
        RoadConditionLabel,
        SeverityLevel,
        SourceType,
        VehiclePassabilityRequest,
        VehicleType,
    )

    lon1, lat1 = float(body.origin[0]), float(body.origin[1])
    lon2, lat2 = float(body.destination[0]), float(body.destination[1])
    osrm_url = (
        f"https://router.project-osrm.org/route/v1/driving/"
        f"{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson&alternatives=true"
    )

    try:
        async with httpx.AsyncClient(timeout=15.0, headers={"User-Agent": _USER_AGENT}) as client:
            r = await client.get(osrm_url)
            r.raise_for_status()
            osrm_data = r.json()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Real-time routing service is temporarily unavailable ({type(exc).__name__}).",
        ) from exc

    routes = osrm_data.get("routes") or []
    if not routes:
        return {
            "data": {
                "status": "no_route",
                "message": "No driving route found between the selected locations.",
                "primary_route": None,
                "alternatives": [],
                "weather": {"available": False},
            }
        }

    mid_lat = (lat1 + lat2) / 2.0
    mid_lon = (lon1 + lon2) / 2.0
    weather = await _fetch_weather(mid_lat, mid_lon)

    primary = routes[0]
    distance_km = round(float(primary["distance"]) / 1000.0, 2)
    base_duration_min = float(primary["duration"]) / 60.0

    # Vehicle speed & monsoon flood delay factors (explicitly estimated/simulated)
    vehicle_factor = {
        "two_wheeler": 0.95,
        "car": 1.0,
        "ambulance": 0.92,
        "fire_truck": 1.28,
    }[body.vehicle]
    flood_delay_factor = 1.0 + (body.flood_level / 100.0) * 0.85
    eta_minutes = round(base_duration_min * vehicle_factor * flood_delay_factor, 1)

    # Invoke REAL Member 3 Passability Engine!
    m3_vehicle_map = {
        "two_wheeler": VehicleType.TWO_WHEELER,
        "car": VehicleType.CAR,
        "ambulance": VehicleType.AMBULANCE,
        "fire_truck": VehicleType.TRUCK,
    }
    conditions: list[RoadConditionLabel] = []
    severity = SeverityLevel.NONE
    est_water_cm: float | None = None

    if body.flood_level >= 70:
        conditions.append(RoadConditionLabel.WATERLOGGING)
        severity = SeverityLevel.HIGH
        est_water_cm = round(body.flood_level * 0.35, 1)
    elif body.flood_level >= 30:
        conditions.append(RoadConditionLabel.WATERLOGGING)
        severity = SeverityLevel.MODERATE
        est_water_cm = round(body.flood_level * 0.25, 1)
    else:
        conditions.append(RoadConditionLabel.NORMAL)

    live_rain = float(weather.get("precipitation_mm") or 0.0) if weather.get("available") else 0.0
    if live_rain >= 5.0 and RoadConditionLabel.WATERLOGGING not in conditions:
        conditions.append(RoadConditionLabel.WATERLOGGING)
        severity = SeverityLevel.MODERATE

    assessor = RuleBasedPassabilityAssessor()
    pass_res = assessor.assess(
        VehiclePassabilityRequest(
            road_segment_id="live-osrm-corridor",
            vehicle_type=m3_vehicle_map[body.vehicle],
            observed_conditions=conditions,
            severity=severity,
            water_depth_cm=est_water_cm,
            road_width_meters=None,  # Unknown width on general OSM corridor — kept honest!
            evidence_freshness=EvidenceFreshness.FRESH if weather.get("available") else EvidenceFreshness.UNKNOWN,
            evidence_sources=[SourceType.SYSTEM_DERIVED],
            has_field_verification=False,
        )
    )

    alternatives = [
        {
            "type": "Feature",
            "geometry": alt["geometry"],
            "properties": {
                "distance_km": round(float(alt["distance"]) / 1000.0, 2),
                "eta_minutes": round(
                    (float(alt["duration"]) / 60.0) * vehicle_factor * flood_delay_factor, 1
                ),
            },
        }
        for alt in routes[1:]
    ]

    return {
        "data": {
            "status": "route_found",
            "vehicle": body.vehicle,
            "flood_level": body.flood_level,
            "distance_km": distance_km,
            "eta_minutes": eta_minutes,
            "primary_route": {
                "type": "Feature",
                "geometry": primary["geometry"],
                "properties": {
                    "distance_km": distance_km,
                    "eta_minutes": eta_minutes,
                    "vehicle": body.vehicle,
                },
            },
            "alternatives": alternatives,
            "weather": weather,
            "vehicle_assessment": {
                "passability": pass_res.passability.value,
                "status": pass_res.status.value,
                "reasons": pass_res.reasons,
                "missing_information": pass_res.missing_information,
                "warnings": pass_res.warnings,
            },
            "note": "Real road geometry via OpenStreetMap/OSRM · Weather via Open-Meteo · Flood impact is simulated.",
        }
    }
