"""Deterministic UUIDv5 generation and ORM-aligned GIS record transformations."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timezone
from typing import Any

from geoalchemy2 import WKTElement

import app.models  # noqa: F401
from app.database.base import Base
from app.models.enums import DataProvenance, HumanVerificationStatus
from database.seed.errors import SeedValidationError
from database.seed.source import LoadedBaselineBundle
from database.seed.validation import parse_tz_iso8601

# Fixed, documented UUIDv5 namespace for deterministic baseline seed identities.
GAONREACH_SEED_UUID_NAMESPACE = uuid.uuid5(
    uuid.NAMESPACE_URL,
    "https://gaonreach.local/seed/baseline/v1",
)

AUTHORIZED_BASELINE_TABLES: tuple[str, ...] = (
    "villages",
    "road_nodes",
    "road_segments",
    "facilities",
    "landmarks",
    "residential_access_points",
    "road_observations",
)


@dataclass(frozen=True, slots=True)
class PreparedRow:
    """Normalized database-ready record aligned with an ORM table."""

    table_name: str
    external_code: str
    record_id: uuid.UUID
    values: dict[str, Any]
    geom_ewkt: str | None = None


@dataclass(frozen=True, slots=True)
class PreparedSeedDataset:
    """All 7 tables of transformed baseline records in FK dependency order."""

    village_code: str
    village_id: uuid.UUID
    tables: dict[str, tuple[PreparedRow, ...]]
    total_records: int
    unique_uuid_count: int


def deterministic_entity_uuid(
    village_code: str,
    entity_type: str,
    external_code: str,
) -> uuid.UUID:
    """Generate a repeatable UUIDv5 scoped by (village_code, entity_type, external_code)."""
    if not village_code or not entity_type or not external_code:
        raise SeedValidationError("UUID generation requires non-empty village, type, and code.")
    canonical_name = f"{village_code} / {entity_type} / {external_code}"
    return uuid.uuid5(GAONREACH_SEED_UUID_NAMESPACE, canonical_name)


def _to_utc_datetime(raw: str, *, context: str, field: str) -> Any:
    return parse_tz_iso8601(raw, context=context, field=field).astimezone(timezone.utc)


def _map_country_iso2(country_name: str) -> str:
    cleaned = country_name.strip().lower()
    if cleaned in {"india", "in"}:
        return "IN"
    raise SeedValidationError(f"Unsupported country mapping to ISO-2: {country_name!r}")


def _point_ewkt_and_element(coords: list[float]) -> tuple[str, WKTElement]:
    lon, lat = float(coords[0]), float(coords[1])
    wkt = f"POINT({lon} {lat})"
    return f"SRID=4326;{wkt}", WKTElement(wkt, srid=4326)


def _linestring_ewkt_and_element(coords: list[list[float]]) -> tuple[str, WKTElement]:
    vertex_str = ", ".join(f"{float(pt[0])} {float(pt[1])}" for pt in coords)
    wkt = f"LINESTRING({vertex_str})"
    return f"SRID=4326;{wkt}", WKTElement(wkt, srid=4326)


def _map_observation_verification(raw_state: str) -> str:
    """Preserve simulated_verified/disputed/unverified; normalize freshness 'stale' -> 'unverified'."""
    if raw_state == "stale":
        return HumanVerificationStatus.UNVERIFIED.value
    return raw_state


def _validate_row_against_orm_table(row: PreparedRow) -> None:
    """Verify every prepared column matches Base.metadata schema & required NOT NULL columns."""
    table = Base.metadata.tables[row.table_name]
    table_cols = set(table.columns.keys())
    provided_cols = set(row.values.keys())
    unknown = provided_cols - table_cols
    if unknown:
        raise SeedValidationError(
            f"Prepared row {row.table_name}({row.external_code}) has unknown columns: {sorted(unknown)}"
        )

    for col in table.columns:
        if col.name in row.values:
            continue
        has_default = col.default is not None or col.server_default is not None
        if not col.nullable and not has_default:
            raise SeedValidationError(
                f"Prepared row {row.table_name}({row.external_code}) missing required column '{col.name}'."
            )


def map_baseline_bundle(bundle: LoadedBaselineBundle) -> PreparedSeedDataset:
    """Transform a validated LoadedBaselineBundle into ordered ORM-compatible rows."""
    v = bundle.village
    village_code = str(v["village_id"])
    village_uuid = deterministic_entity_uuid(village_code, "village", village_code)

    center_ewkt, center_elem = _point_ewkt_and_element(v["center"])
    village_row = PreparedRow(
        table_name="villages",
        external_code=village_code,
        record_id=village_uuid,
        values={
            "id": village_uuid,
            "village_code": village_code,
            "name": v["name"],
            "district": v.get("district"),  # Null when absent; never fabricate
            "state": v["state"],
            "country_code": _map_country_iso2(v["country"]),
            "center_geom": center_elem,
            "bounding_box": v["bounding_box"],
            "provenance": v["provenance"],
            "is_synthetic": bool(v["is_synthetic"]),
            "dataset_version": bundle.dataset_version,
            "disclaimer": v.get("disclaimer"),
            "reference_timestamp": _to_utc_datetime(
                v["reference_timestamp"], context="village.json", field="reference_timestamp"
            ),
        },
        geom_ewkt=center_ewkt,
    )

    checksum_meta = {
        "dataset_id": (
            bundle.dataset_metadata.get("dataset_id")
            if isinstance(bundle.dataset_metadata, dict)
            else "gaonreach-anandapur-v1"
        ),
        "dataset_version": bundle.dataset_version,
        "provenance_scope": "synthetic_baseline",
    }

    # 2. Road nodes
    node_uuid_map: dict[str, uuid.UUID] = {}
    node_rows: list[PreparedRow] = []
    for feat in bundle.nodes["features"]:
        p = feat["properties"]
        code = str(p["id"])
        uid = deterministic_entity_uuid(village_code, "road_node", code)
        node_uuid_map[code] = uid
        ewkt, geom_elem = _point_ewkt_and_element(feat["geometry"]["coordinates"])
        node_rows.append(
            PreparedRow(
                table_name="road_nodes",
                external_code=code,
                record_id=uid,
                values={
                    "id": uid,
                    "village_id": village_uuid,
                    "node_code": code,
                    "name": p["name"],
                    "node_type": p["node_type"],
                    "geom": geom_elem,
                    "is_entry_point": bool(p["is_entry_point"]),
                    "is_handover_candidate": bool(p["is_handover_candidate"]),
                    "provenance": DataProvenance.SYNTHETIC.value,
                    "verification_status": p["verification_status"],
                    "is_synthetic": True,
                    "source_name": p["source"],
                    "source_metadata": checksum_meta,
                    "observed_at": None,
                },
                geom_ewkt=ewkt,
            )
        )

    # 3. Road segments
    road_uuid_map: dict[str, uuid.UUID] = {}
    road_rows: list[PreparedRow] = []
    for feat in bundle.roads["features"]:
        p = feat["properties"]
        code = str(p["id"])
        uid = deterministic_entity_uuid(village_code, "road_segment", code)
        road_uuid_map[code] = uid
        ewkt, geom_elem = _linestring_ewkt_and_element(feat["geometry"]["coordinates"])
        road_rows.append(
            PreparedRow(
                table_name="road_segments",
                external_code=code,
                record_id=uid,
                values={
                    "id": uid,
                    "village_id": village_uuid,
                    "segment_code": code,
                    "start_node_id": node_uuid_map[p["start_node_id"]],
                    "end_node_id": node_uuid_map[p["end_node_id"]],
                    "name": p["name"],
                    "geom": geom_elem,
                    "length_m": float(p["length_m"]),
                    "width_m": float(p["width_m"]) if p["width_m"] is not None else None,
                    "surface": p.get("surface"),
                    "road_type": p["road_type"],
                    "baseline_condition": p["condition"],
                    "is_bidirectional": bool(p["is_bidirectional"]),
                    "is_bridge": bool(p["is_bridge"]),
                    "waterlogging_prone": bool(p["waterlogging_prone"]),
                    "drainage_quality": p.get("drainage_quality"),
                    "physical_restrictions": None,
                    "is_closed_confirmed": False,
                    "provenance": DataProvenance.SYNTHETIC.value,
                    "verification_status": p["verification_status"],
                    "is_synthetic": True,
                    "source_name": p["source"],
                    "source_metadata": checksum_meta,
                    "observed_at": None,
                },
                geom_ewkt=ewkt,
            )
        )

    # 4. Facilities
    fac_rows: list[PreparedRow] = []
    for feat in bundle.facilities["features"]:
        p = feat["properties"]
        code = str(p["id"])
        uid = deterministic_entity_uuid(village_code, "facility", code)
        ewkt, geom_elem = _point_ewkt_and_element(feat["geometry"]["coordinates"])
        fac_rows.append(
            PreparedRow(
                table_name="facilities",
                external_code=code,
                record_id=uid,
                values={
                    "id": uid,
                    "village_id": village_uuid,
                    "facility_code": code,
                    "name": p["name"],
                    "category": p["category"],
                    "access_node_id": node_uuid_map[p["access_node_id"]],
                    "geom": geom_elem,
                    "description": p.get("description"),
                    "accessibility_metadata": p.get("accessibility_metadata"),
                    "is_operational": None,
                    "provenance": DataProvenance.SYNTHETIC.value,
                    "verification_status": p["verification_status"],
                    "is_synthetic": True,
                    "source_name": p["source"],
                    "source_metadata": checksum_meta,
                },
                geom_ewkt=ewkt,
            )
        )

    # 5. Landmarks
    lmk_rows: list[PreparedRow] = []
    for feat in bundle.landmarks["features"]:
        p = feat["properties"]
        code = str(p["id"])
        uid = deterministic_entity_uuid(village_code, "landmark", code)
        ewkt, geom_elem = _point_ewkt_and_element(feat["geometry"]["coordinates"])
        node_ref = p.get("node_id")
        lmk_rows.append(
            PreparedRow(
                table_name="landmarks",
                external_code=code,
                record_id=uid,
                values={
                    "id": uid,
                    "village_id": village_uuid,
                    "landmark_code": code,
                    "name": p["name"],
                    "category": p["category"],
                    "node_id": node_uuid_map[node_ref] if node_ref is not None else None,
                    "geom": geom_elem,
                    "local_aliases": list(p["local_aliases"]),
                    "hindi_aliases": list(p["hindi_aliases"]),
                    "description": p.get("description"),
                    "provenance": DataProvenance.SYNTHETIC.value,
                    "verification_status": p["verification_status"],
                    "is_synthetic": True,
                    "source_name": p["source"],
                },
                geom_ewkt=ewkt,
            )
        )

    # 6. Residential access points
    res_rows: list[PreparedRow] = []
    for feat in bundle.residential_access["features"]:
        p = feat["properties"]
        code = str(p["id"])
        uid = deterministic_entity_uuid(village_code, "residential_access", code)
        ewkt, geom_elem = _point_ewkt_and_element(feat["geometry"]["coordinates"])
        res_rows.append(
            PreparedRow(
                table_name="residential_access_points",
                external_code=code,
                record_id=uid,
                values={
                    "id": uid,
                    "village_id": village_uuid,
                    "access_code": code,
                    "restricted_label": p["name"],
                    "cluster_name": p["cluster"],
                    "node_id": node_uuid_map[p["node_id"]],
                    "geom": geom_elem,
                    "provenance": DataProvenance.SYNTHETIC.value,
                    "verification_status": p["verification_status"],
                    "is_synthetic": True,
                    "source_name": p["source"],
                },
                geom_ewkt=ewkt,
            )
        )

    # 7. Road observations
    obs_doc = bundle.observations
    obs_ref_ts = obs_doc["reference_timestamp"]
    obs_rows: list[PreparedRow] = []
    for item in obs_doc["observations"]:
        code = str(item["observation_id"])
        uid = deterministic_entity_uuid(village_code, "observation", code)
        raw_state = str(item["verification_state"])
        ev_meta: dict[str, Any] = {
            "raw_verification_state": raw_state,
            "reference_timestamp": obs_ref_ts,
        }
        if raw_state == "stale":
            ev_meta["freshness_status"] = "stale"
        obs_rows.append(
            PreparedRow(
                table_name="road_observations",
                external_code=code,
                record_id=uid,
                values={
                    "id": uid,
                    "observation_code": code,
                    "village_id": village_uuid,
                    "segment_id": road_uuid_map[item["segment_id"]],
                    "report_id": None,
                    "source_type": item["source_type"],
                    "condition": item["condition"],
                    "severity": item["severity"],
                    "confidence": None,  # Never fabricate confidence
                    "verification_status": _map_observation_verification(raw_state),
                    "provenance": DataProvenance.SYNTHETIC.value,
                    "is_synthetic": True,
                    "description": item["description"],
                    "observed_at": _to_utc_datetime(
                        item["observed_at"],
                        context=f"observations.json({code})",
                        field="observed_at",
                    ),
                    "expires_at": None,
                    "evidence_metadata": ev_meta,
                },
                geom_ewkt=None,
            )
        )

    tables_ordered: dict[str, tuple[PreparedRow, ...]] = {
        "villages": (village_row,),
        "road_nodes": tuple(node_rows),
        "road_segments": tuple(road_rows),
        "facilities": tuple(fac_rows),
        "landmarks": tuple(lmk_rows),
        "residential_access_points": tuple(res_rows),
        "road_observations": tuple(obs_rows),
    }

    seen_uuids: set[uuid.UUID] = set()
    total = 0
    for tbl in AUTHORIZED_BASELINE_TABLES:
        for row in tables_ordered[tbl]:
            _validate_row_against_orm_table(row)
            if row.record_id in seen_uuids:
                raise SeedValidationError(
                    f"Duplicate UUID collision detected across entities: {row.record_id}"
                )
            seen_uuids.add(row.record_id)
            total += 1

    return PreparedSeedDataset(
        village_code=village_code,
        village_id=village_uuid,
        tables=tables_ordered,
        total_records=total,
        unique_uuid_count=len(seen_uuids),
    )
