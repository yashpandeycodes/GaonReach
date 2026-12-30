"""Serialization helpers and frontend ``RouteOverlayItem`` adapters."""

from __future__ import annotations

from typing import Any, Mapping


def to_frontend_route_overlay(
    route_result: Mapping[str, Any],
    *,
    route_id: str | None = None,
    label: str | None = None,
    role: str | None = None,
    is_fixture: bool = False,
    is_simulated: bool = False,
) -> dict[str, Any] | None:
    """Convert a backend route result into frontend ``RouteOverlayItem`` shape.

    Uses ``role: "reference"`` for distance-only routes and ``role: "primary"``
    for vehicle-aware routes (unless overridden via ``role``).
    Returns ``None`` if no LineString route geometry exists.
    """
    if route_result.get("status") != "route_found" or not route_result.get("geometry"):
        return None

    origin = str(route_result["origin_node_id"])
    dest = str(route_result["destination_node_id"])
    algo = str(route_result.get("algorithm", "dijkstra"))
    is_veh = bool(route_result.get("is_vehicle_aware", False))
    veh = route_result.get("vehicle")
    metrics = route_result.get("metrics") or {}
    resolved_role = role or ("primary" if is_veh else "reference")

    default_label = (
        f"{str(veh).replace('_', ' ').title()} route ({algo.upper()}: {origin} → {dest})"
        if is_veh and veh
        else f"Shortest-distance reference ({algo.upper()}: {origin} → {dest})"
    )

    return {
        "id": route_id or f"{resolved_role}_{origin}_{dest}_{veh or algo}",
        "label": label or default_label,
        "role": resolved_role,
        "geometry": route_result["geometry"],
        "segmentIds": list(route_result["segment_ids"]),
        "totalDistanceM": route_result["total_distance_m"],
        "isFixture": bool(is_fixture),
        "isSimulated": bool(is_simulated),
        "explanation": route_result.get("explanation"),
        "uncertaintyFlags": list(
            route_result.get("uncertainty_flags")
            or metrics.get("uncertainty_flags", [])
        ),
    }
