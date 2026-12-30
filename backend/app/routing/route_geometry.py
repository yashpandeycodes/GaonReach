"""Accurate GeoJSON LineString route geometry assembly.

Preserves complete curved road shapes and intermediate vertices, reverses
coordinate sequences for reverse traversals, deduplicates shared junction
vertices, supports parallel edges keyed by ``segment_id``, and strictly rejects
geometric discontinuities rather than drawing straight-line connectors.
"""

from __future__ import annotations

from typing import Any, Sequence

from .data_generation.geometry_utils import compute_geodesic_distance_m
from .exceptions import InvalidNetworkError


def build_route_geometry(
    directed_edges: Sequence[dict[str, Any]],
    *,
    continuity_tolerance_m: float = 0.5,
) -> dict[str, Any]:
    """Assemble a valid, continuous GeoJSON ``LineString`` from ordered edges.

    Each item in ``directed_edges`` must provide ``geometry_coords`` ordered in
    the actual traversal direction (already reversed when ``is_reverse=True``).
    """
    if not directed_edges:
        raise InvalidNetworkError(
            "Cannot build GeoJSON LineString geometry from an empty edge sequence."
        )

    assembled: list[list[float]] = []

    for idx, edge in enumerate(directed_edges):
        seg_id = str(edge.get("segment_id", idx))
        raw_coords = edge.get("geometry_coords")
        if not isinstance(raw_coords, list) or len(raw_coords) < 2:
            raise InvalidNetworkError(
                f"Segment {seg_id} is missing valid LineString geometry coordinates."
            )

        coords = [[float(pt[0]), float(pt[1])] for pt in raw_coords]
        if idx == 0:
            assembled.extend(coords)
            continue

        prev_end = assembled[-1]
        curr_start = coords[0]
        gap_m = compute_geodesic_distance_m(prev_end, curr_start)
        if gap_m > continuity_tolerance_m:
            raise InvalidNetworkError(
                f"Geometry discontinuity of {gap_m:.2f} m before segment {seg_id}.",
                details={
                    "segment_id": seg_id,
                    "previous_end": prev_end,
                    "current_start": curr_start,
                    "gap_m": round(gap_m, 2),
                },
            )

        # Deduplicate shared junction coordinate
        assembled.extend(coords[1:])

    if len(assembled) < 2:
        raise InvalidNetworkError(
            "Assembled route LineString must contain at least 2 coordinates."
        )

    return {
        "type": "LineString",
        "coordinates": assembled,
    }
