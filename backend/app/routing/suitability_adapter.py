"""Adapter normalizing Member 3 suitability assessments and mock fixtures.

Important:
- Missing assessments are **never** treated as confirmed suitability.
- AI confidence is kept strictly separate from suitability status.
- ``MockSuitabilityProvider`` is explicitly labelled mock/synthetic and is
  never invoked silently as a fallback when production assessments are omitted.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Mapping, Sequence

from .constants import RoadCondition, VehicleCategory
from .exceptions import InvalidVehicleError, RoutingError
from .interfaces import VehicleSuitabilityAssessment
from .vehicle_profiles import parse_vehicle_category

CanonicalSuitabilityStatus = Literal[
    "suitable", "caution", "restricted", "unsuitable", "unknown"
]
FreshnessStatus = Literal["fresh", "aging", "stale", "unknown"]

DEFAULT_MOCK_SUITABILITY_PATH = (
    Path(__file__).resolve().parents[3]
    / "datasets"
    / "gis"
    / "synthetic"
    / "suitability_assessments.json"
)


@dataclass(frozen=True)
class NormalizedSuitability:
    """Routing-internal canonical representation of a segment's vehicle suitability."""

    segment_id: str
    vehicle: VehicleCategory
    status: CanonicalSuitabilityStatus = "unknown"
    condition: RoadCondition = RoadCondition.UNKNOWN
    confidence: float | None = None
    reasons: tuple[str, ...] = ()
    evidence_status: str = "unknown"
    freshness_status: FreshnessStatus = "unknown"
    observed_at: datetime | None = None
    source: str = "unknown"
    requires_verification: bool = True
    has_conflict: bool = False
    is_mock: bool = False
    record_count: int = 0
    raw_statuses: tuple[str, ...] = field(default_factory=tuple)


def _parse_timestamp(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str) and value.strip():
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    raise ValueError(f"Invalid ISO 8601 timestamp: {value!r}")


def _compute_freshness(
    explicit_freshness: Any,
    observed_at: datetime | None,
    reference_time: datetime | None,
) -> FreshnessStatus:
    if isinstance(explicit_freshness, str) and explicit_freshness in {
        "fresh",
        "aging",
        "stale",
    }:
        return explicit_freshness  # type: ignore[return-value]
    if observed_at is not None and reference_time is not None:
        age_hours = (reference_time - observed_at).total_seconds() / 3600.0
        if age_hours <= 24.0:
            return "fresh"
        if age_hours <= 168.0:
            return "aging"
        return "stale"
    return "unknown"


def _map_status(raw_status: Any) -> CanonicalSuitabilityStatus:
    val = str(raw_status or "unknown").strip().lower()
    mapping: dict[str, CanonicalSuitabilityStatus] = {
        "passable": "suitable",
        "suitable": "suitable",
        "caution": "caution",
        "restricted": "restricted",
        "impassable": "unsuitable",
        "unsuitable": "unsuitable",
        "unknown": "unknown",
    }
    if val not in mapping:
        raise RoutingError(
            f"Unsupported suitability status '{raw_status}'.",
            code="invalid_suitability_payload",
            details={"status": raw_status},
        )
    return mapping[val]


def _map_condition(raw_cond: Any) -> RoadCondition:
    if raw_cond is None:
        return RoadCondition.UNKNOWN
    if isinstance(raw_cond, RoadCondition):
        return raw_cond
    val = str(raw_cond).strip().lower()
    try:
        return RoadCondition(val)
    except ValueError:
        return RoadCondition.UNKNOWN


def _normalize_single_record(
    item: VehicleSuitabilityAssessment | Mapping[str, Any],
    *,
    reference_time: datetime | None = None,
) -> NormalizedSuitability:
    if isinstance(item, VehicleSuitabilityAssessment):
        seg_id = item.segment_id
        veh = item.vehicle
        status = _map_status(item.passability)
        condition = item.condition
        confidence = item.confidence
        reasons = tuple(item.restriction_codes) + (
            (item.explanation,) if item.explanation else ()
        )
        evidence_status = item.verification_status.value
        observed_at = item.evidence_timestamp
        freshness = _compute_freshness(
            item.freshness_status, observed_at, reference_time
        )
        source = item.provenance.value
        requires_verification = item.verification_status.value not in {
            "confirmed",
            "simulated_verified",
        }
        is_mock = False
    elif isinstance(item, Mapping):
        seg_id = str(item.get("segment_id", "")).strip()
        if not seg_id:
            raise RoutingError(
                "Suitability assessment missing required 'segment_id'.",
                code="invalid_suitability_payload",
            )
        if "vehicle" not in item:
            raise InvalidVehicleError("Suitability assessment missing 'vehicle'.")
        veh = parse_vehicle_category(item["vehicle"])
        raw_st = item.get("status", item.get("passability", "unknown"))
        status = _map_status(raw_st)
        condition = _map_condition(item.get("condition"))
        conf = item.get("confidence")
        confidence = float(conf) if conf is not None else None
        raw_reasons = item.get("reasons", item.get("restriction_codes", ()))
        reasons = tuple(str(r) for r in raw_reasons) if raw_reasons else ()
        if item.get("explanation"):
            reasons = reasons + (str(item["explanation"]),)
        evidence_status = str(
            item.get("evidence_status", item.get("verification_status", "unknown"))
        )
        observed_at = _parse_timestamp(
            item.get("observed_at", item.get("evidence_timestamp"))
        )
        freshness = _compute_freshness(
            item.get("freshness_status"), observed_at, reference_time
        )
        source = str(item.get("source", item.get("provenance", "unknown")))
        requires_verification = bool(
            item.get(
                "requires_verification",
                evidence_status not in {"confirmed", "simulated_verified"},
            )
        )
        is_mock = bool(item.get("is_mock", source == "synthetic_mock"))
    else:
        raise RoutingError(
            f"Unsupported suitability assessment payload type: {type(item).__name__}",
            code="invalid_suitability_payload",
        )

    if evidence_status == "stale" and freshness == "unknown":
        freshness = "stale"

    return NormalizedSuitability(
        segment_id=seg_id,
        vehicle=veh,
        status=status,
        condition=condition,
        confidence=confidence,
        reasons=reasons,
        evidence_status=evidence_status,
        freshness_status=freshness,
        observed_at=observed_at,
        source=source,
        requires_verification=requires_verification,
        has_conflict=(evidence_status == "disputed"),
        is_mock=is_mock,
        record_count=1,
        raw_statuses=(status,),
    )


def normalize_suitability_assessments(
    assessments: Sequence[VehicleSuitabilityAssessment | Mapping[str, Any]] | None,
    *,
    vehicle: VehicleCategory,
    reference_time: datetime | None = None,
) -> dict[str, NormalizedSuitability]:
    """Normalize assessments for ``vehicle``, detecting conflicts across records.

    When multiple assessments exist for the same ``segment_id``:
    - If they disagree on suitability (e.g. ``suitable`` vs. ``caution``/``unsuitable``)
      or any record is marked ``disputed``, ``has_conflict`` is set to ``True``.
    - The most conservative (restrictive) status is retained for safety, while
      preserving the newest observation metadata.
    """
    if not assessments:
        return {}

    severity_rank: dict[CanonicalSuitabilityStatus, int] = {
        "unsuitable": 4,
        "restricted": 3,
        "caution": 2,
        "unknown": 1,
        "suitable": 0,
    }

    grouped: dict[str, list[NormalizedSuitability]] = {}
    for raw in assessments:
        norm = _normalize_single_record(raw, reference_time=reference_time)
        if norm.vehicle != vehicle:
            continue
        grouped.setdefault(norm.segment_id, []).append(norm)

    result: dict[str, NormalizedSuitability] = {}
    for seg_id, items in grouped.items():
        if len(items) == 1:
            result[seg_id] = items[0]
            continue

        distinct_known = {i.status for i in items if i.status != "unknown"}
        has_conflict = len(distinct_known) > 1 or any(i.has_conflict for i in items)

        # Pick newest non-null timestamp for metadata, but most conservative status.
        newest = max(
            items,
            key=lambda i: (
                i.observed_at.timestamp() if i.observed_at else float("-inf")
            ),
        )
        strictest = max(items, key=lambda i: severity_rank[i.status])
        combined_reasons = tuple(
            dict.fromkeys(r for item in items for r in item.reasons)
        )
        result[seg_id] = NormalizedSuitability(
            segment_id=seg_id,
            vehicle=vehicle,
            status=strictest.status,
            condition=(
                newest.condition
                if newest.condition != RoadCondition.UNKNOWN
                else strictest.condition
            ),
            confidence=newest.confidence,
            reasons=combined_reasons,
            evidence_status="disputed" if has_conflict else newest.evidence_status,
            freshness_status=newest.freshness_status,
            observed_at=newest.observed_at,
            source=newest.source,
            requires_verification=any(i.requires_verification for i in items),
            has_conflict=has_conflict,
            is_mock=any(i.is_mock for i in items),
            record_count=len(items),
            raw_statuses=tuple(i.status for i in items),
        )

    return result


class MockSuitabilityProvider:
    """Explicitly labelled mock provider for Phase 4 demos when Member 3 is absent."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self.payload = payload
        self.is_mock = True
        self.provenance = str(payload.get("provenance", "mock_suitability_provider"))

    @classmethod
    def from_file(
        cls, path: Path | str | None = None
    ) -> MockSuitabilityProvider:
        target = Path(path) if path is not None else DEFAULT_MOCK_SUITABILITY_PATH
        if not target.is_file():
            raise FileNotFoundError(f"Mock suitability file not found: {target}")
        data = json.loads(target.read_text(encoding="utf-8"))
        return cls(data)

    def get_assessments(
        self, vehicle: VehicleCategory | str | None = None
    ) -> list[dict[str, Any]]:
        items = list(self.payload.get("assessments", []))
        if vehicle is None:
            return items
        target_v = parse_vehicle_category(vehicle).value
        return [
            item
            for item in items
            if str(item.get("vehicle", "")).strip().lower() == target_v
        ]
