"""Strict offline schema, enumeration, relational, and geospatial validation."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.models.enums import (
    DataProvenance,
    FacilityCategory,
    HumanVerificationStatus,
    NodeType,
    ObservationSourceType,
    RoadCondition,
    RoadSurface,
    RoadType,
    SeverityLevel,
)
from database.seed.errors import SeedValidationError
from database.seed.source import LoadedBaselineBundle

EXPECTED_COUNTS: dict[str, int] = {
    "villages": 1,
    "road_nodes": 34,
    "road_segments": 48,
    "facilities": 8,
    "landmarks": 10,
    "residential_access_points": 12,
    "road_observations": 10,
}

EXPECTED_ID_SETS: dict[str, frozenset[str]] = {
    "villages": frozenset({"V-001"}),
    "road_nodes": frozenset(f"N-{i:03d}" for i in range(1, 35)),
    "road_segments": frozenset(f"R-{i:03d}" for i in range(1, 49)),
    "facilities": frozenset(f"F-{i:03d}" for i in range(1, 9)),
    "landmarks": frozenset(f"L-{i:03d}" for i in range(1, 11)),
    "residential_access_points": frozenset(f"H-{i:03d}" for i in range(1, 13)),
    "road_observations": frozenset(f"OBS-{i:03d}" for i in range(1, 11)),
}

ALLOWED_OBSERVATION_VERIFICATION_STATES: frozenset[str] = frozenset(
    {m.value for m in HumanVerificationStatus} | {"stale"}
)

ENDPOINT_NODE_TOLERANCE_M = 0.01


@dataclass(frozen=True, slots=True)
class ValidationSummary:
    """Verified structural, geospatial, and semantic counts from offline validation."""

    village_code: str
    village_name: str
    crs: str
    table_counts: dict[str, int]
    total_records: int
    missing_references: int
    geometry_errors: int
    unknown_road_condition_count: int
    stale_observation_codes: tuple[str, ...]
    synthetic_provenance_verified: bool


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise SeedValidationError(message)


def _is_real_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _require_str(obj: dict[str, Any], key: str, *, context: str, max_len: int) -> str:
    val = obj.get(key)
    _require(isinstance(val, str) and len(val.strip()) > 0, f"{context}: missing or empty '{key}'.")
    _require(len(val) <= max_len, f"{context}: '{key}' exceeds max length {max_len}.")
    return val


def _require_optional_str(
    obj: dict[str, Any], key: str, *, context: str, max_len: int | None = None
) -> str | None:
    val = obj.get(key)
    if val is None:
        return None
    _require(isinstance(val, str), f"{context}: '{key}' must be string or null.")
    if max_len is not None:
        _require(len(val) <= max_len, f"{context}: '{key}' exceeds max length {max_len}.")
    return val


def _require_bool(obj: dict[str, Any], key: str, *, context: str) -> bool:
    val = obj.get(key)
    _require(isinstance(val, bool), f"{context}: '{key}' must be boolean.")
    return val


def _require_enum(
    value: Any, enum_cls: Any, *, field: str, context: str, nullable: bool = False
) -> str | None:
    if value is None and nullable:
        return None
    allowed = {m.value for m in enum_cls}
    _require(
        isinstance(value, str) and value in allowed,
        f"{context}: invalid {field}={value!r}; allowed={sorted(allowed)}.",
    )
    return value


def parse_tz_iso8601(value: Any, *, context: str, field: str) -> datetime:
    """Validate and parse timezone-aware ISO 8601 timestamp."""
    _require(isinstance(value, str) and len(value.strip()) > 0, f"{context}: missing '{field}'.")
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        raise SeedValidationError(f"{context}: invalid ISO 8601 timestamp in '{field}'.") from None
    _require(dt.tzinfo is not None, f"{context}: timestamp '{field}' must include a timezone offset.")
    return dt


def wgs84_geodesic_distance_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Compute ellipsoid geodesic distance in metres using Vincenty's inverse formula on WGS84."""
    if abs(lon1 - lon2) < 1e-12 and abs(lat1 - lat2) < 1e-12:
        return 0.0
    a = 6378137.0
    f = 1.0 / 298.257223563
    b = (1.0 - f) * a
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    u1 = math.atan((1.0 - f) * math.tan(phi1))
    u2 = math.atan((1.0 - f) * math.tan(phi2))
    dlon = math.radians(lon2 - lon1)
    lam = dlon
    sin_u1, cos_u1 = math.sin(u1), math.cos(u1)
    sin_u2, cos_u2 = math.sin(u2), math.cos(u2)
    cos_sq_alpha = 1.0
    sin_sigma = 0.0
    cos_sigma = 1.0
    sigma = 0.0
    cos2_sigma_m = 0.0
    for _ in range(100):
        sin_lam, cos_lam = math.sin(lam), math.cos(lam)
        sin_sigma = math.sqrt(
            (cos_u2 * sin_lam) ** 2 + (cos_u1 * sin_u2 - sin_u1 * cos_u2 * cos_lam) ** 2
        )
        if sin_sigma == 0.0:
            return 0.0
        cos_sigma = sin_u1 * sin_u2 + cos_u1 * cos_u2 * cos_lam
        sigma = math.atan2(sin_sigma, cos_sigma)
        sin_alpha = cos_u1 * cos_u2 * sin_lam / sin_sigma
        cos_sq_alpha = 1.0 - sin_alpha**2
        cos2_sigma_m = (
            cos_sigma - 2.0 * sin_u1 * sin_u2 / cos_sq_alpha if cos_sq_alpha != 0.0 else 0.0
        )
        c_val = (f / 16.0) * cos_sq_alpha * (4.0 + f * (4.0 - 3.0 * cos_sq_alpha))
        lam_prev = lam
        lam = dlon + (1.0 - c_val) * f * sin_alpha * (
            sigma
            + c_val * sin_sigma * (cos2_sigma_m + c_val * cos_sigma * (-1.0 + 2.0 * cos2_sigma_m**2))
        )
        if abs(lam - lam_prev) < 1e-12:
            break
    u_sq = cos_sq_alpha * (a**2 - b**2) / (b**2)
    a_coef = 1.0 + (u_sq / 16384.0) * (4096.0 + u_sq * (-768.0 + u_sq * (320.0 - 175.0 * u_sq)))
    b_coef = (u_sq / 1024.0) * (256.0 + u_sq * (-128.0 + u_sq * (74.0 - 47.0 * u_sq)))
    delta_sigma = b_coef * sin_sigma * (
        cos2_sigma_m
        + (b_coef / 4.0)
        * (
            cos_sigma * (-1.0 + 2.0 * cos2_sigma_m**2)
            - (b_coef / 6.0)
            * cos2_sigma_m
            * (-3.0 + 4.0 * sin_sigma**2)
            * (-3.0 + 4.0 * cos2_sigma_m**2)
        )
    )
    return b * a_coef * (sigma - delta_sigma)


def _validate_lon_lat(
    coords: Any,
    *,
    context: str,
    bbox: tuple[float, float, float, float] | None = None,
) -> tuple[float, float]:
    _require(
        isinstance(coords, list) and len(coords) == 2,
        f"{context}: geometry coordinates must be a 2-element [lon, lat] list.",
    )
    lon, lat = coords
    _require(
        _is_real_number(lon) and _is_real_number(lat),
        f"{context}: coordinates must be finite real numbers (non-bool).",
    )
    lon_f, lat_f = float(lon), float(lat)
    _require(-180.0 <= lon_f <= 180.0, f"{context}: longitude {lon_f} out of range [-180, 180].")
    _require(-90.0 <= lat_f <= 90.0, f"{context}: latitude {lat_f} out of range [-90, 90].")
    if bbox is not None:
        min_lon, min_lat, max_lon, max_lat = bbox
        if not (min_lon <= lon_f <= max_lon and min_lat <= lat_f <= max_lat):
            swapped_hint = ""
            if min_lon <= lat_f <= max_lon and min_lat <= lon_f <= max_lat:
                swapped_hint = " (coordinates appear to be [lat, lon] instead of [lon, lat])"
            raise SeedValidationError(
                f"{context}: coordinate [{lon_f}, {lat_f}] falls outside village bounding box "
                f"{list(bbox)}{swapped_hint}."
            )
    return lon_f, lat_f


def _validate_feature_collection(
    doc: dict[str, Any],
    *,
    table: str,
    filename: str,
    strict_baseline: bool,
) -> list[dict[str, Any]]:
    _require(
        doc.get("type") == "FeatureCollection",
        f"{filename}: GeoJSON root 'type' must be 'FeatureCollection'.",
    )
    features = doc.get("features")
    _require(isinstance(features, list), f"{filename}: GeoJSON 'features' must be a list.")

    seen_ids: list[str] = []
    for idx, feat in enumerate(features):
        ctx = f"{filename}#feature[{idx}]"
        _require(isinstance(feat, dict) and feat.get("type") == "Feature", f"{ctx}: invalid Feature.")
        _require(isinstance(feat.get("geometry"), dict), f"{ctx}: missing geometry object.")
        _require(isinstance(feat.get("properties"), dict), f"{ctx}: missing properties object.")
        ext_id = _require_str(feat["properties"], "id", context=ctx, max_len=64)
        seen_ids.append(ext_id)

    _validate_identifier_set(seen_ids, table=table, filename=filename, strict_baseline=strict_baseline)
    return features


def _validate_identifier_set(
    ids: list[str], *, table: str, filename: str, strict_baseline: bool
) -> None:
    counts = Counter(ids)
    dups = sorted(k for k, v in counts.items() if v > 1)
    _require(not dups, f"{filename}: duplicate external identifiers found: {dups}.")

    if not strict_baseline:
        return

    expected_count = EXPECTED_COUNTS[table]
    _require(
        len(ids) == expected_count,
        f"{filename}: expected {expected_count} records for '{table}', got {len(ids)}.",
    )
    actual_set = set(ids)
    expected_set = EXPECTED_ID_SETS[table]
    missing = sorted(expected_set - actual_set)
    unexpected = sorted(actual_set - expected_set)
    _require(
        not missing and not unexpected,
        f"{filename}: identifier set mismatch for '{table}' "
        f"(missing={missing}, unexpected={unexpected}).",
    )


def validate_baseline_bundle(
    bundle: LoadedBaselineBundle,
    *,
    strict_baseline: bool = True,
) -> ValidationSummary:
    """Validate schemas, IDs, coordinates, WGS84 bounds, FKs, enums, and timestamps offline."""
    v = bundle.village
    v_ctx = "village.json"
    village_code = _require_str(v, "village_id", context=v_ctx, max_len=32)
    if strict_baseline:
        _require(
            village_code in EXPECTED_ID_SETS["villages"],
            f"{v_ctx}: expected village_id 'V-001', got {village_code!r}.",
        )
    village_name = _require_str(v, "name", context=v_ctx, max_len=160)
    _require_str(v, "state", context=v_ctx, max_len=120)
    country = _require_str(v, "country", context=v_ctx, max_len=64)
    _require(
        country.strip().lower() in {"india", "in"},
        f"{v_ctx}: unsupported country {country!r} (cannot map cleanly to ISO-2).",
    )
    crs = _require_str(v, "crs", context=v_ctx, max_len=32)
    _require(crs == "EPSG:4326", f"{v_ctx}: expected crs='EPSG:4326', got {crs!r}.")
    _require(
        v.get("coordinate_order") == ["longitude", "latitude"],
        f"{v_ctx}: coordinate_order must be ['longitude', 'latitude'].",
    )
    is_synth = _require_bool(v, "is_synthetic", context=v_ctx)
    _require(is_synth is True, f"{v_ctx}: baseline dataset must declare is_synthetic=true.")
    v_prov = _require_enum(v.get("provenance"), DataProvenance, field="provenance", context=v_ctx)
    _require(v_prov == DataProvenance.SYNTHETIC.value, f"{v_ctx}: provenance must be 'synthetic'.")
    _require_optional_str(v, "disclaimer", context=v_ctx)
    parse_tz_iso8601(v.get("reference_timestamp"), context=v_ctx, field="reference_timestamp")

    bbox_obj = v.get("bounding_box")
    _require(isinstance(bbox_obj, dict), f"{v_ctx}: missing 'bounding_box' object.")
    raw_bbox = bbox_obj.get("bbox")
    _require(
        isinstance(raw_bbox, list) and len(raw_bbox) == 4 and all(_is_real_number(x) for x in raw_bbox),
        f"{v_ctx}: bounding_box.bbox must contain 4 finite numbers.",
    )
    bbox = (float(raw_bbox[0]), float(raw_bbox[1]), float(raw_bbox[2]), float(raw_bbox[3]))
    _require(
        -180.0 <= bbox[0] < bbox[2] <= 180.0 and -90.0 <= bbox[1] < bbox[3] <= 90.0,
        f"{v_ctx}: invalid bounding_box bounds {list(bbox)}.",
    )
    _validate_lon_lat(v.get("center"), context=f"{v_ctx}.center", bbox=bbox)

    # 2. Road nodes
    node_features = _validate_feature_collection(
        bundle.nodes, table="road_nodes", filename="nodes.geojson", strict_baseline=strict_baseline
    )
    node_coords: dict[str, tuple[float, float]] = {}
    for feat in node_features:
        p = feat["properties"]
        nid = p["id"]
        ctx = f"nodes.geojson({nid})"
        _require(
            _require_str(p, "village_id", context=ctx, max_len=32) == village_code,
            f"{ctx}: cross-village reference {p.get('village_id')!r} != {village_code!r}.",
        )
        _require_str(p, "name", context=ctx, max_len=160)
        _require_enum(p.get("node_type"), NodeType, field="node_type", context=ctx)
        _require_bool(p, "is_entry_point", context=ctx)
        _require_bool(p, "is_handover_candidate", context=ctx)
        src = _require_enum(p.get("source"), DataProvenance, field="source", context=ctx)
        _require(src == DataProvenance.SYNTHETIC.value, f"{ctx}: expected source='synthetic'.")
        _require_enum(
            p.get("verification_status"),
            HumanVerificationStatus,
            field="verification_status",
            context=ctx,
        )
        geom = feat["geometry"]
        _require(geom.get("type") == "Point", f"{ctx}: expected Point geometry.")
        node_coords[nid] = _validate_lon_lat(geom.get("coordinates"), context=ctx, bbox=bbox)

    # 3. Road segments
    road_features = _validate_feature_collection(
        bundle.roads, table="road_segments", filename="roads.geojson", strict_baseline=strict_baseline
    )
    road_ids: set[str] = set()
    unknown_road_condition_count = 0
    for feat in road_features:
        p = feat["properties"]
        rid = p["id"]
        ctx = f"roads.geojson({rid})"
        road_ids.add(rid)
        _require(
            _require_str(p, "village_id", context=ctx, max_len=32) == village_code,
            f"{ctx}: cross-village reference {p.get('village_id')!r} != {village_code!r}.",
        )
        _require_str(p, "name", context=ctx, max_len=160)
        start_id = _require_str(p, "start_node_id", context=ctx, max_len=64)
        end_id = _require_str(p, "end_node_id", context=ctx, max_len=64)
        _require(start_id != end_id, f"{ctx}: self-loop road segment ({start_id} == {end_id}).")
        _require(start_id in node_coords, f"{ctx}: missing start_node_id {start_id!r}.")
        _require(end_id in node_coords, f"{ctx}: missing end_node_id {end_id!r}.")

        length_m = p.get("length_m")
        _require(_is_real_number(length_m) and float(length_m) > 0.0, f"{ctx}: length_m must be > 0.")
        width_m = p.get("width_m")
        if width_m is not None:
            _require(
                _is_real_number(width_m) and float(width_m) > 0.0,
                f"{ctx}: width_m must be NULL or > 0.",
            )

        _require_enum(p.get("surface"), RoadSurface, field="surface", context=ctx, nullable=True)
        _require_enum(p.get("road_type"), RoadType, field="road_type", context=ctx)
        cond = _require_enum(p.get("condition"), RoadCondition, field="condition", context=ctx)
        if cond == RoadCondition.UNKNOWN.value:
            unknown_road_condition_count += 1
        _require_bool(p, "is_bidirectional", context=ctx)
        _require_bool(p, "is_bridge", context=ctx)
        _require_bool(p, "waterlogging_prone", context=ctx)
        _require_optional_str(p, "drainage_quality", context=ctx, max_len=32)
        src = _require_enum(p.get("source"), DataProvenance, field="source", context=ctx)
        _require(src == DataProvenance.SYNTHETIC.value, f"{ctx}: expected source='synthetic'.")
        _require_enum(
            p.get("verification_status"),
            HumanVerificationStatus,
            field="verification_status",
            context=ctx,
        )

        geom = feat["geometry"]
        _require(geom.get("type") == "LineString", f"{ctx}: expected LineString geometry.")
        coords = geom.get("coordinates")
        _require(
            isinstance(coords, list) and len(coords) >= 2,
            f"{ctx}: LineString must contain at least 2 vertices.",
        )
        parsed_pts: list[tuple[float, float]] = []
        for idx, pt in enumerate(coords):
            parsed_pts.append(_validate_lon_lat(pt, context=f"{ctx}[{idx}]", bbox=bbox))
            if idx > 0:
                _require(
                    parsed_pts[idx] != parsed_pts[idx - 1],
                    f"{ctx}: duplicate consecutive vertex at index {idx}.",
                )
        _require(
            len(set(parsed_pts)) >= 2,
            f"{ctx}: LineString must contain at least 2 distinct vertices.",
        )
        geodesic_total_m = sum(
            wgs84_geodesic_distance_m(*parsed_pts[i], *parsed_pts[i + 1])
            for i in range(len(parsed_pts) - 1)
        )
        _require(geodesic_total_m > 0.0, f"{ctx}: degenerate zero-length LineString geometry.")

        d_start = wgs84_geodesic_distance_m(*parsed_pts[0], *node_coords[start_id])
        d_end = wgs84_geodesic_distance_m(*parsed_pts[-1], *node_coords[end_id])
        _require(
            d_start <= ENDPOINT_NODE_TOLERANCE_M,
            f"{ctx}: LineString start vertex does not match start_node_id {start_id!r} "
            f"(offset={d_start:.4f} m).",
        )
        _require(
            d_end <= ENDPOINT_NODE_TOLERANCE_M,
            f"{ctx}: LineString end vertex does not match end_node_id {end_id!r} "
            f"(offset={d_end:.4f} m).",
        )

    # 4. Facilities
    fac_features = _validate_feature_collection(
        bundle.facilities, table="facilities", filename="facilities.geojson", strict_baseline=strict_baseline
    )
    for feat in fac_features:
        p = feat["properties"]
        fid = p["id"]
        ctx = f"facilities.geojson({fid})"
        _require(
            _require_str(p, "village_id", context=ctx, max_len=32) == village_code,
            f"{ctx}: cross-village reference.",
        )
        _require_str(p, "name", context=ctx, max_len=160)
        _require_enum(p.get("category"), FacilityCategory, field="category", context=ctx)
        acc_node = _require_str(p, "access_node_id", context=ctx, max_len=64)
        _require(acc_node in node_coords, f"{ctx}: missing access_node_id {acc_node!r}.")
        _require_optional_str(p, "description", context=ctx)
        acc_meta = p.get("accessibility_metadata")
        _require(
            acc_meta is None or isinstance(acc_meta, dict),
            f"{ctx}: accessibility_metadata must be JSON object or null.",
        )
        src = _require_enum(p.get("source"), DataProvenance, field="source", context=ctx)
        _require(src == DataProvenance.SYNTHETIC.value, f"{ctx}: expected source='synthetic'.")
        _require_enum(
            p.get("verification_status"),
            HumanVerificationStatus,
            field="verification_status",
            context=ctx,
        )
        geom = feat["geometry"]
        _require(geom.get("type") == "Point", f"{ctx}: expected Point geometry.")
        _validate_lon_lat(geom.get("coordinates"), context=ctx, bbox=bbox)

    # 5. Landmarks
    lmk_features = _validate_feature_collection(
        bundle.landmarks, table="landmarks", filename="landmarks.geojson", strict_baseline=strict_baseline
    )
    for feat in lmk_features:
        p = feat["properties"]
        lid = p["id"]
        ctx = f"landmarks.geojson({lid})"
        _require(
            _require_str(p, "village_id", context=ctx, max_len=32) == village_code,
            f"{ctx}: cross-village reference.",
        )
        _require_str(p, "name", context=ctx, max_len=160)
        _require_str(p, "category", context=ctx, max_len=64)
        nid = _require_optional_str(p, "node_id", context=ctx, max_len=64)
        if nid is not None:
            _require(nid in node_coords, f"{ctx}: missing node_id {nid!r}.")
        for alias_key in ("local_aliases", "hindi_aliases"):
            aliases = p.get(alias_key)
            _require(
                isinstance(aliases, list)
                and all(isinstance(item, str) and len(item) <= 160 for item in aliases),
                f"{ctx}: '{alias_key}' must be a list of strings (<= 160 chars).",
            )
        _require_optional_str(p, "description", context=ctx)
        src = _require_enum(p.get("source"), DataProvenance, field="source", context=ctx)
        _require(src == DataProvenance.SYNTHETIC.value, f"{ctx}: expected source='synthetic'.")
        _require_enum(
            p.get("verification_status"),
            HumanVerificationStatus,
            field="verification_status",
            context=ctx,
        )
        geom = feat["geometry"]
        _require(geom.get("type") == "Point", f"{ctx}: expected Point geometry.")
        _validate_lon_lat(geom.get("coordinates"), context=ctx, bbox=bbox)

    # 6. Residential access points
    res_features = _validate_feature_collection(
        bundle.residential_access,
        table="residential_access_points",
        filename="residential_access.geojson",
        strict_baseline=strict_baseline,
    )
    for feat in res_features:
        p = feat["properties"]
        hid = p["id"]
        ctx = f"residential_access.geojson({hid})"
        _require(
            _require_str(p, "village_id", context=ctx, max_len=32) == village_code,
            f"{ctx}: cross-village reference.",
        )
        _require_str(p, "name", context=ctx, max_len=160)
        _require_str(p, "cluster", context=ctx, max_len=120)
        nid = _require_str(p, "node_id", context=ctx, max_len=64)
        _require(nid in node_coords, f"{ctx}: missing node_id {nid!r}.")
        src = _require_enum(p.get("source"), DataProvenance, field="source", context=ctx)
        _require(src == DataProvenance.SYNTHETIC.value, f"{ctx}: expected source='synthetic'.")
        _require_enum(
            p.get("verification_status"),
            HumanVerificationStatus,
            field="verification_status",
            context=ctx,
        )
        geom = feat["geometry"]
        _require(geom.get("type") == "Point", f"{ctx}: expected Point geometry.")
        _validate_lon_lat(geom.get("coordinates"), context=ctx, bbox=bbox)

    # 7. Observations
    obs_doc = bundle.observations
    obs_ctx = "observations.json"
    _require(
        _require_str(obs_doc, "village_id", context=obs_ctx, max_len=32) == village_code,
        f"{obs_ctx}: cross-village reference.",
    )
    _require(_require_bool(obs_doc, "is_synthetic", context=obs_ctx) is True, f"{obs_ctx}: must be synthetic.")
    obs_prov = _require_enum(obs_doc.get("provenance"), DataProvenance, field="provenance", context=obs_ctx)
    _require(obs_prov == DataProvenance.SYNTHETIC.value, f"{obs_ctx}: provenance must be 'synthetic'.")
    parse_tz_iso8601(obs_doc.get("reference_timestamp"), context=obs_ctx, field="reference_timestamp")
    obs_items = obs_doc.get("observations")
    _require(isinstance(obs_items, list), f"{obs_ctx}: 'observations' must be a list.")

    obs_ids: list[str] = []
    stale_codes: list[str] = []
    for idx, item in enumerate(obs_items):
        _require(isinstance(item, dict), f"{obs_ctx}[{idx}]: observation must be object.")
        oid = _require_str(item, "observation_id", context=f"{obs_ctx}[{idx}]", max_len=64)
        obs_ids.append(oid)
        item_ctx = f"{obs_ctx}({oid})"
        seg_id = _require_str(item, "segment_id", context=item_ctx, max_len=64)
        _require(seg_id in road_ids, f"{item_ctx}: missing segment_id {seg_id!r}.")
        _require_enum(item.get("condition"), RoadCondition, field="condition", context=item_ctx)
        _require_enum(item.get("severity"), SeverityLevel, field="severity", context=item_ctx)
        _require_enum(
            item.get("source_type"), ObservationSourceType, field="source_type", context=item_ctx
        )
        verif_state = item.get("verification_state")
        _require(
            isinstance(verif_state, str) and verif_state in ALLOWED_OBSERVATION_VERIFICATION_STATES,
            f"{item_ctx}: unsupported verification_state={verif_state!r}.",
        )
        if verif_state == "stale":
            stale_codes.append(oid)
        _require(_require_bool(item, "is_synthetic", context=item_ctx) is True, f"{item_ctx}: is_synthetic must be true.")
        _require_str(item, "description", context=item_ctx, max_len=2000)
        parse_tz_iso8601(item.get("observed_at"), context=item_ctx, field="observed_at")

    _validate_identifier_set(
        obs_ids, table="road_observations", filename=obs_ctx, strict_baseline=strict_baseline
    )

    table_counts = {
        "villages": 1,
        "road_nodes": len(node_features),
        "road_segments": len(road_features),
        "facilities": len(fac_features),
        "landmarks": len(lmk_features),
        "residential_access_points": len(res_features),
        "road_observations": len(obs_items),
    }

    return ValidationSummary(
        village_code=village_code,
        village_name=village_name,
        crs=crs,
        table_counts=table_counts,
        total_records=sum(table_counts.values()),
        missing_references=0,
        geometry_errors=0,
        unknown_road_condition_count=unknown_road_condition_count,
        stale_observation_codes=tuple(stale_codes),
        synthetic_provenance_verified=True,
    )
