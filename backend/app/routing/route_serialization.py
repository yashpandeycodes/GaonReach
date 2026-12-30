"""Serialization helpers and frontend ``RouteOverlayItem`` adapters."""

from __future__ import annotations

from typing import Any, Mapping


def to_frontend_route_overlay(
    route_result: Mapping[str, Any],
    *,
    route_id: str | None = None,
    label: str | None = None,
    is_fixture: bool = False,
    is_simulated: bool = False,
) -> dict[str, Any] | None:
    """Convert a backend shortest-path result into frontend ``RouteOverlayItem`` shape.

    Always uses ``role: "reference"`` for Phase 3 distance-only routes so they
    are never misrepresented as vehicle-aware emergency recommendations.
    Returns ``None`` if no LineString route geometry exists (e.g., ``no_route``
    or ``same_location``).
    """
    if route_result.get("status") != "route_found" or not route_result.get("geometry"):
        return None

    origin = str(route_result["origin_node_id"])
    dest = str(route_result["destination_node_id"])
    algo = str(route_result.get("algorithm", "dijkstra"))
    metrics = route_result.get("metrics") or {}

    return {
        "id": route_id or f"ref_{origin}_{dest}_{algo}",
        "label": label
        or f"Shortest-distance reference ({algo.upper()}: {origin} → {dest})",
        "role": "reference",
        "geometry": route_result["geometry"],
        "segmentIds": list(route_result["segment_ids"]),
        "totalDistanceM": route_result["total_distance_m"],
        "isFixture": bool(is_fixture),
        "isSimulated": bool(is_simulated),
        "explanation": route_result.get("explanation"),
        "uncertaintyFlags": list(metrics.get("uncertainty_flags", [])),
    }
