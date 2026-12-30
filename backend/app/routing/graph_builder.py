"""Road network graph construction using NetworkX MultiDiGraph.

Supports:
- Bidirectional and one-way road segments.
- Parallel road segments between the same node pair (keyed by ``segment_id``).
- Preserving full physical road attributes and WGS84 geometries.
- Non-mutating ingestion from either Phase 0 Pydantic models (``RoadNode``,
  ``RoadSegment``) or Phase 1 GeoJSON FeatureCollections via ``dataset_loader``.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

import networkx as nx

from .dataset_loader import load_complete_network
from .exceptions import InvalidCoordinateError, InvalidNetworkError
from .interfaces import RoadNode, RoadSegment


def _validate_lon_lat(coord: Sequence[float], label: str) -> tuple[float, float]:
    if not isinstance(coord, (list, tuple)) or len(coord) < 2:
        raise InvalidCoordinateError(f"{label}: expected [longitude, latitude] pair.")
    lon, lat = coord[0], coord[1]
    if (
        isinstance(lon, bool)
        or isinstance(lat, bool)
        or not isinstance(lon, (int, float))
        or not isinstance(lat, (int, float))
    ):
        raise InvalidCoordinateError(f"{label}: non-numeric coordinate {coord!r}.")
    lon_f, lat_f = float(lon), float(lat)
    if not (math.isfinite(lon_f) and math.isfinite(lat_f)):
        raise InvalidCoordinateError(f"{label}: non-finite coordinate {coord!r}.")
    if not (-180.0 <= lon_f <= 180.0 and -90.0 <= lat_f <= 90.0):
        raise InvalidCoordinateError(
            f"{label}: coordinate out of WGS84 bounds ({lon_f}, {lat_f})."
        )
    return (lon_f, lat_f)


@dataclass
class VillageRoadGraph:
    """Wrapper around a NetworkX ``MultiDiGraph`` storing physical road metadata.

    Implements the Phase 0 ``RoadNetworkGraph`` structural protocol via
    ``node_count`` and ``edge_count`` properties.
    """

    graph: nx.MultiDiGraph
    village_id: str = "unknown"
    village_name: str = "Unknown Village"
    provenance: str = "unknown"
    physical_segment_ids: frozenset[str] = field(default_factory=frozenset)
    facility_nodes: dict[str, list[str]] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def node_count(self) -> int:
        return self.graph.number_of_nodes()

    @property
    def edge_count(self) -> int:
        return self.graph.number_of_edges()

    @property
    def physical_segment_count(self) -> int:
        return len(self.physical_segment_ids)

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        if node_id not in self.graph:
            return None
        return dict(self.graph.nodes[node_id])

    def has_segment(self, segment_id: str) -> bool:
        return segment_id in self.physical_segment_ids

    def get_physical_segments(self) -> list[dict[str, Any]]:
        """Return unique physical road segments without double-counting reverse edges."""
        seen: set[str] = set()
        result: list[dict[str, Any]] = []
        for _u, _v, _key, data in self.graph.edges(keys=True, data=True):
            if data.get("is_reverse", False):
                continue
            seg_id = str(data["segment_id"])
            if seg_id in seen:
                continue
            seen.add(seg_id)
            result.append(copy.deepcopy(data))
        result.sort(key=lambda item: str(item["segment_id"]))
        return result


class RoadGraphBuilder:
    """Builds validated ``VillageRoadGraph`` instances from models or GeoJSON."""

    def __init__(self, *, allow_self_loops: bool = False) -> None:
        self.allow_self_loops = allow_self_loops

    def build_from_models(
        self,
        nodes: Sequence[RoadNode],
        segments: Sequence[RoadSegment],
        *,
        village_id: str = "unknown",
        village_name: str = "Custom Network",
        provenance: str = "unknown",
    ) -> VillageRoadGraph:
        """Build a ``MultiDiGraph`` from Phase 0 ``RoadNode`` and ``RoadSegment`` models."""
        node_dicts: list[dict[str, Any]] = []
        for node in nodes:
            lon, lat = _validate_lon_lat(
                node.geometry.coordinates, f"Node {node.node_id}"
            )
            node_dicts.append(
                {
                    "id": node.node_id,
                    "name": node.name or node.node_id,
                    "lon": lon,
                    "lat": lat,
                    "node_type": node.node_type,
                    "village_id": village_id,
                    "is_entry_point": node.node_type == "boundary",
                    "is_handover_candidate": False,
                    "source": node.provenance.value,
                    "verification_status": node.verification_status.value,
                    "facility_ids": [],
                }
            )

        seg_dicts: list[dict[str, Any]] = []
        for seg in segments:
            coords = [
                list(_validate_lon_lat(pt, f"Segment {seg.segment_id}"))
                for pt in seg.geometry.coordinates
            ]
            seg_dicts.append(
                {
                    "id": seg.segment_id,
                    "name": seg.segment_id,
                    "start_node_id": seg.from_node_id,
                    "end_node_id": seg.to_node_id,
                    "length_m": float(seg.length_m),
                    "width_m": float(seg.width_m) if seg.width_m is not None else None,
                    "road_type": None,
                    "surface": seg.surface,
                    "condition": seg.condition.value,
                    "is_bidirectional": bool(seg.bidirectional),
                    "is_bridge": False,
                    "is_closed_confirmed": bool(seg.is_closed_confirmed),
                    "waterlogging_prone": False,
                    "drainage_quality": None,
                    "coordinates": coords,
                    "source": seg.provenance.value,
                    "verification_status": seg.verification_status.value,
                    "confidence": seg.confidence,
                    "observed_at": (
                        seg.observed_at.isoformat() if seg.observed_at else None
                    ),
                    "village_id": village_id,
                }
            )

        return self._assemble_graph(
            node_dicts,
            seg_dicts,
            village_id=village_id,
            village_name=village_name,
            provenance=provenance,
        )

    def build_from_geojson(
        self,
        network_data: Mapping[str, Any],
    ) -> VillageRoadGraph:
        """Build a ``MultiDiGraph`` from a Phase 1 ``load_complete_network()`` dict."""
        village = network_data.get("village", {})
        nodes_fc = network_data.get("nodes", {})
        roads_fc = network_data.get("roads", {})
        facilities_fc = network_data.get("facilities", {})
        observations_doc = network_data.get("observations", {})

        village_id = str(village.get("village_id", "unknown"))
        village_name = str(village.get("name", "Unknown Village"))
        provenance = str(village.get("provenance", "synthetic"))

        # Map facilities to their access nodes without mutating inputs
        facility_nodes: dict[str, list[str]] = {}
        for feat in facilities_fc.get("features", []):
            props = feat.get("properties", {})
            fid = str(props.get("id", ""))
            nid = str(props.get("access_node_id", ""))
            if fid and nid:
                facility_nodes.setdefault(nid, []).append(fid)

        # Latest observation lookup per segment (kept separate from geometry)
        latest_obs: dict[str, dict[str, Any]] = {}
        for obs in observations_doc.get("observations", []):
            sid = str(obs.get("segment_id", ""))
            ts = str(obs.get("observed_at", ""))
            prev = latest_obs.get(sid)
            if prev is None or ts > str(prev.get("observed_at", "")):
                latest_obs[sid] = copy.deepcopy(obs)

        node_dicts: list[dict[str, Any]] = []
        for feat in nodes_fc.get("features", []):
            props = feat.get("properties", {})
            nid = str(props.get("id", ""))
            lon, lat = _validate_lon_lat(
                feat.get("geometry", {}).get("coordinates", []),
                f"Node {nid}",
            )
            node_dicts.append(
                {
                    "id": nid,
                    "name": str(props.get("name", nid)),
                    "lon": lon,
                    "lat": lat,
                    "node_type": str(props.get("node_type", "junction")),
                    "village_id": str(props.get("village_id", village_id)),
                    "is_entry_point": bool(props.get("is_entry_point", False)),
                    "is_handover_candidate": bool(
                        props.get("is_handover_candidate", False)
                    ),
                    "source": str(props.get("source", provenance)),
                    "verification_status": str(
                        props.get("verification_status", "unverified")
                    ),
                    "facility_ids": sorted(facility_nodes.get(nid, [])),
                }
            )

        seg_dicts: list[dict[str, Any]] = []
        for feat in roads_fc.get("features", []):
            props = feat.get("properties", {})
            rid = str(props.get("id", ""))
            raw_coords = feat.get("geometry", {}).get("coordinates", [])
            if not isinstance(raw_coords, list) or len(raw_coords) < 2:
                raise InvalidNetworkError(
                    f"Road segment {rid} must have a LineString with >= 2 coordinates."
                )
            coords = [list(_validate_lon_lat(pt, f"Segment {rid}")) for pt in raw_coords]
            obs = latest_obs.get(rid)
            seg_dicts.append(
                {
                    "id": rid,
                    "name": str(props.get("name", rid)),
                    "start_node_id": str(props.get("start_node_id", "")),
                    "end_node_id": str(props.get("end_node_id", "")),
                    "length_m": float(props.get("length_m", 0.0)),
                    "width_m": (
                        float(props["width_m"])
                        if props.get("width_m") is not None
                        else None
                    ),
                    "road_type": props.get("road_type"),
                    "surface": props.get("surface"),
                    "condition": str(props.get("condition", "unknown")),
                    "is_bidirectional": bool(props.get("is_bidirectional", True)),
                    "is_bridge": bool(props.get("is_bridge", False)),
                    "is_closed_confirmed": bool(props.get("is_closed_confirmed", False)),
                    "waterlogging_prone": bool(props.get("waterlogging_prone", False)),
                    "drainage_quality": props.get("drainage_quality"),
                    "coordinates": coords,
                    "source": str(props.get("source", provenance)),
                    "verification_status": str(
                        props.get("verification_status", "unverified")
                    ),
                    "confidence": None,
                    "observed_at": obs.get("observed_at") if obs else None,
                    "observation": obs,
                    "village_id": str(props.get("village_id", village_id)),
                }
            )

        return self._assemble_graph(
            node_dicts,
            seg_dicts,
            village_id=village_id,
            village_name=village_name,
            provenance=provenance,
            facility_nodes=facility_nodes,
            metadata={"bounding_box": copy.deepcopy(village.get("bounding_box"))},
        )

    def _assemble_graph(
        self,
        node_dicts: Sequence[dict[str, Any]],
        seg_dicts: Sequence[dict[str, Any]],
        *,
        village_id: str,
        village_name: str,
        provenance: str,
        facility_nodes: dict[str, list[str]] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> VillageRoadGraph:
        graph = nx.MultiDiGraph()
        seen_nodes: set[str] = set()

        for nd in node_dicts:
            nid = str(nd["id"])
            if not nid:
                raise InvalidNetworkError("Node id cannot be empty.")
            if nid in seen_nodes:
                raise InvalidNetworkError(f"Duplicate node id detected: {nid}.")
            seen_nodes.add(nid)
            graph.add_node(nid, **copy.deepcopy(nd))

        seen_segments: set[str] = set()
        for seg in seg_dicts:
            seg_id = str(seg["id"])
            if not seg_id:
                raise InvalidNetworkError("Road segment id cannot be empty.")
            if seg_id in seen_segments:
                raise InvalidNetworkError(
                    f"Duplicate physical road segment id detected: {seg_id}."
                )
            u = str(seg["start_node_id"])
            v = str(seg["end_node_id"])
            if u not in seen_nodes:
                raise InvalidNetworkError(
                    f"Segment {seg_id} references unknown start_node_id '{u}'."
                )
            if v not in seen_nodes:
                raise InvalidNetworkError(
                    f"Segment {seg_id} references unknown end_node_id '{v}'."
                )
            if not self.allow_self_loops and u == v:
                raise InvalidNetworkError(
                    f"Segment {seg_id} is an unsupported self-loop on node '{u}'."
                )
            length_m = float(seg["length_m"])
            if not math.isfinite(length_m) or length_m <= 0.0:
                raise InvalidNetworkError(
                    f"Segment {seg_id} has invalid non-positive/non-finite length_m: {length_m!r}."
                )
            width_m = seg.get("width_m")
            if width_m is not None and (not math.isfinite(float(width_m)) or float(width_m) <= 0.0):
                raise InvalidNetworkError(
                    f"Segment {seg_id} has invalid width_m: {width_m!r}."
                )

            seen_segments.add(seg_id)
            fwd_coords = [list(pt) for pt in seg["coordinates"]]
            base_attrs = {
                "segment_id": seg_id,
                "name": seg.get("name", seg_id),
                "start_node_id": u,
                "end_node_id": v,
                "length_m": length_m,
                "width_m": float(width_m) if width_m is not None else None,
                "road_type": seg.get("road_type"),
                "surface": seg.get("surface"),
                "condition": seg.get("condition", "unknown"),
                "is_bidirectional": bool(seg.get("is_bidirectional", True)),
                "is_bridge": bool(seg.get("is_bridge", False)),
                "is_closed_confirmed": bool(seg.get("is_closed_confirmed", False)),
                "waterlogging_prone": bool(seg.get("waterlogging_prone", False)),
                "drainage_quality": seg.get("drainage_quality"),
                "source": seg.get("source", provenance),
                "verification_status": seg.get("verification_status", "unverified"),
                "confidence": seg.get("confidence"),
                "observed_at": seg.get("observed_at"),
                "observation": copy.deepcopy(seg.get("observation")),
                "village_id": seg.get("village_id", village_id),
            }

            # Key edge strictly by physical segment_id so parallel edges never overwrite.
            graph.add_edge(
                u,
                v,
                key=seg_id,
                **base_attrs,
                traversal_from=u,
                traversal_to=v,
                is_reverse=False,
                geometry_coords=fwd_coords,
            )

            if base_attrs["is_bidirectional"]:
                rev_coords = [list(pt) for pt in reversed(fwd_coords)]
                graph.add_edge(
                    v,
                    u,
                    key=seg_id,
                    **base_attrs,
                    traversal_from=v,
                    traversal_to=u,
                    is_reverse=True,
                    geometry_coords=rev_coords,
                )

        return VillageRoadGraph(
            graph=graph,
            village_id=village_id,
            village_name=village_name,
            provenance=provenance,
            physical_segment_ids=frozenset(seen_segments),
            facility_nodes={k: list(v) for k, v in (facility_nodes or {}).items()},
            metadata=metadata or {},
        )


def build_road_graph(
    nodes: Sequence[RoadNode],
    segments: Sequence[RoadSegment],
    *,
    village_id: str = "unknown",
    village_name: str = "Custom Network",
    provenance: str = "unknown",
) -> VillageRoadGraph:
    """Public helper matching the Phase 0 ``build_road_graph(nodes, segments)`` contract."""
    return RoadGraphBuilder().build_from_models(
        nodes,
        segments,
        village_id=village_id,
        village_name=village_name,
        provenance=provenance,
    )


def build_graph_from_dataset(
    data_dir: Path | str | None = None,
) -> VillageRoadGraph:
    """Load the Phase 1 GeoJSON village dataset and construct its ``VillageRoadGraph``."""
    network_data = load_complete_network(data_dir)
    return RoadGraphBuilder().build_from_geojson(network_data)
