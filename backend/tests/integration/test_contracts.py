"""Automated contract validation tests for GaonReach Phase 0B."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest
from jsonschema import ValidationError

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "contracts" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from validate_contracts import (  # noqa: E402
    EXAMPLES_DIR,
    PROTECTED_OPERATIONS,
    REQUIRED_ENDPOINTS,
    load_schema_registry,
    validate_all_examples,
    validate_example_with_schema,
    validate_openapi_spec,
)


def _load_example(rel_path: str) -> dict:
    return json.loads((EXAMPLES_DIR / rel_path).read_text(encoding="utf-8"))


def test_openapi_spec_is_valid_31_and_complete() -> None:
    spec = validate_openapi_spec()
    assert spec["openapi"] == "3.1.0"
    assert spec["info"]["version"] == "0.1.0"
    paths = spec["paths"]
    for method, path in REQUIRED_ENDPOINTS:
        assert path in paths and method in paths[path]
    for method, path in PROTECTED_OPERATIONS:
        assert paths[path][method].get("security"), f"Missing security on {method} {path}"


def test_all_json_schemas_and_mapped_examples_validate() -> None:
    schemas, registry = load_schema_registry()
    assert len(schemas) == 20
    validated_examples = validate_all_examples(schemas, registry)
    assert len(validated_examples) >= 23


def test_rejects_invalid_coordinates() -> None:
    schemas, registry = load_schema_registry()
    payload = _load_example("reports/report_submit.json")
    payload["location"]["coordinates"] = [181.0, 20.29]
    with pytest.raises(ValidationError):
        validate_example_with_schema(
            payload, "report.schema.json", "/$defs/ReportCreateRequest",
            schemas=schemas, registry=registry,
        )

    payload["location"]["coordinates"] = [85.82, -91.0]
    with pytest.raises(ValidationError):
        validate_example_with_schema(
            payload, "report.schema.json", "/$defs/ReportCreateRequest",
            schemas=schemas, registry=registry,
        )


def test_rejects_invalid_vehicle_category() -> None:
    schemas, registry = load_schema_registry()
    payload = _load_example("routing/route_success.json")
    payload["data"]["vehicle"] = "helicopter"
    with pytest.raises(ValidationError):
        validate_example_with_schema(
            payload, "routing.schema.json", "/$defs/RouteCalculateResponse",
            schemas=schemas, registry=registry,
        )


def test_rejects_negative_and_zero_road_length() -> None:
    schemas, registry = load_schema_registry()
    payload = _load_example("villages/village_roads.json")
    for invalid_len in (-5.0, 0.0):
        bad = copy.deepcopy(payload)
        bad["data"]["roads"]["features"][0]["properties"]["length_m"] = invalid_len
        with pytest.raises(ValidationError):
            validate_example_with_schema(
                bad, "road.schema.json", None, schemas=schemas, registry=registry
            )


def test_rejects_invalid_confidence_ranges() -> None:
    schemas, registry = load_schema_registry()
    payload = _load_example("intelligence/vision_analysis.json")
    for bad_conf in (-0.01, 1.05):
        bad = copy.deepcopy(payload)
        bad["data"]["confidence"] = bad_conf
        with pytest.raises(ValidationError):
            validate_example_with_schema(
                bad, "vision.schema.json", "/$defs/VisionAnalysisResponse",
                schemas=schemas, registry=registry,
            )


def test_rejects_timezone_less_timestamps() -> None:
    schemas, registry = load_schema_registry()
    payload = _load_example("reports/report_submit.json")
    payload["observed_at"] = "2026-12-30T10:00:00"
    with pytest.raises(ValidationError):
        validate_example_with_schema(
            payload, "report.schema.json", "/$defs/ReportCreateRequest",
            schemas=schemas, registry=registry,
        )


def test_enforces_required_identifiers() -> None:
    schemas, registry = load_schema_registry()
    payload = _load_example("villages/village.json")
    del payload["data"]["village_id"]
    with pytest.raises(ValidationError):
        validate_example_with_schema(
            payload, "village.schema.json", "/$defs/VillageDetailResponse",
            schemas=schemas, registry=registry,
        )

    bad_id = _load_example("villages/village.json")
    bad_id["data"]["village_id"] = "INVALID_ID"
    with pytest.raises(ValidationError):
        validate_example_with_schema(
            bad_id, "village.schema.json", "/$defs/VillageDetailResponse",
            schemas=schemas, registry=registry,
        )


def test_error_examples_follow_standard_contract() -> None:
    schemas, registry = load_schema_registry()
    for err_file in (
        "errors/validation_error.json",
        "errors/unauthenticated_error.json",
        "errors/forbidden_error.json",
        "errors/service_unavailable_error.json",
    ):
        payload = _load_example(err_file)
        validate_example_with_schema(
            payload, "errors.schema.json", None, schemas=schemas, registry=registry
        )


def test_simulated_results_preserve_simulation_provenance() -> None:
    schemas, registry = load_schema_registry()
    for sim_file in (
        "simulations/simulation_normal.json",
        "simulations/simulation_heavy_rain.json",
    ):
        payload = _load_example(sim_file)
        assert payload["data"]["is_simulation"] is True
        assert payload["data"]["is_simulated"] is True
        assert payload["data"]["provenance"] == "simulated"

        bad = copy.deepcopy(payload)
        bad["data"]["provenance"] = "observed"
        with pytest.raises(ValidationError):
            validate_example_with_schema(
                bad, "simulation.schema.json", "/$defs/SimulationResponse",
                schemas=schemas, registry=registry,
            )


def test_unknown_evidence_and_null_measurements_are_accepted() -> None:
    schemas, registry = load_schema_registry()
    obs = _load_example("villages/village_observations.json")
    stale_obs = obs["data"]["observations"][1]
    assert stale_obs["condition"] == "unknown"
    assert stale_obs["freshness_status"] == "stale"
    assert stale_obs["confidence"] is None

    roads = _load_example("villages/village_roads.json")
    assert roads["data"]["roads"]["features"][1]["properties"]["width_m"] is None

    suit = _load_example("intelligence/vehicle_suitability.json")
    suit["data"]["suitability"] = "unknown"
    suit["data"]["condition"] = "unknown"
    suit["data"]["freshness_status"] = "unknown"
    suit["data"]["evidence_timestamp"] = None
    suit["data"]["confidence"] = None
    validate_example_with_schema(
        suit, "passability.schema.json", "/$defs/PassabilityResponse",
        schemas=schemas, registry=registry,
    )


def test_residential_authorization_contract_declarations() -> None:
    """Verify OpenAPI contract declares 401/403 and residential access rules (static spec check, not runtime HTTP)."""
    spec = validate_openapi_spec()
    paths = spec["paths"]

    res_op = paths["/api/v1/villages/{id}/residential-access"]["get"]
    assert res_op.get("security") == [{"BearerAuth": []}]
    assert "401" in res_op["responses"] and "403" in res_op["responses"]

    for method, path in (
        ("get", "/api/v1/villages/{id}/nodes"),
        ("post", "/api/v1/routes/calculate"),
        ("post", "/api/v1/routes/handover"),
        ("post", "/api/v1/simulations/monsoon"),
        ("get", "/api/v1/villages/{id}/bottlenecks"),
    ):
        op = paths[path][method]
        assert "401" in op["responses"], f"Missing 401 on {method.upper()} {path}"
        assert "403" in op["responses"], f"Missing 403 on {method.upper()} {path}"
        desc = op.get("description", "").lower()
        assert "residential" in desc and "emergency_responder" in desc


def test_public_observations_use_sanitized_schema() -> None:
    """Verify public observation schema rejects PII, storage paths, transcripts, and unsafe refs."""
    schemas, registry = load_schema_registry()
    payload = _load_example("villages/village_observations.json")
    assert payload["data"]["observations"][0]["is_sanitized"] is True

    for forbidden_key in (
        "reporter_id",
        "user_id",
        "storage_object_path",
        "signed_url",
        "raw_voice_transcript",
        "household_coordinates",
    ):
        bad = copy.deepcopy(payload)
        bad["data"]["observations"][0][forbidden_key] = "leaked"
        with pytest.raises(ValidationError):
            validate_example_with_schema(
                bad, "evidence.schema.json", "/$defs/VillageObservationsResponse",
                schemas=schemas, registry=registry,
            )

    bad_ref = copy.deepcopy(payload)
    bad_ref["data"]["observations"][0]["evidence_references"] = ["road-reports/private/audio.wav"]
    with pytest.raises(ValidationError):
        validate_example_with_schema(
            bad_ref, "evidence.schema.json", "/$defs/VillageObservationsResponse",
            schemas=schemas, registry=registry,
        )


def test_media_ownership_and_storage_privacy_contract() -> None:
    """Verify media upload schema hides internal storage paths and enforces ownership lifecycle metadata."""
    schemas, registry = load_schema_registry()
    media = _load_example("reports/media_upload.json")
    assert media["data"]["ownership_scope"] == "uploader_only"
    assert media["data"]["attachment_status"] == "unattached"

    for private_key in ("storage_bucket", "storage_object_path"):
        bad = copy.deepcopy(media)
        bad["data"][private_key] = "road-reports/secret/path.jpg"
        with pytest.raises(ValidationError):
            validate_example_with_schema(
                bad, "media.schema.json", "/$defs/MediaUploadResponse",
                schemas=schemas, registry=registry,
            )

    spec = validate_openapi_spec()
    create_report_op = spec["paths"]["/api/v1/reports"]["post"]
    assert "403" in create_report_op["responses"]
    assert "409" in create_report_op["responses"]
    assert "uploader" in create_report_op["description"].lower()


def test_synthetic_provenance_and_staleness_preserve_verification_history() -> None:
    """Verify synthetic records keep synthetic provenance and staleness preserves confirmed history."""
    schemas, registry = load_schema_registry()

    roads = _load_example("villages/village_roads.json")
    r001_props = roads["data"]["roads"]["features"][0]["properties"]
    assert r001_props["is_synthetic"] is True
    assert r001_props["provenance"] == "synthetic"
    assert r001_props["verification_status"] == "simulated_verified"

    obs = _load_example("villages/village_observations.json")
    aged_confirmed = copy.deepcopy(obs)
    aged_confirmed["data"]["observations"][0]["freshness_status"] = "stale"
    aged_confirmed["data"]["observations"][0]["verification_status"] = "confirmed"
    validate_example_with_schema(
        aged_confirmed, "evidence.schema.json", "/$defs/VillageObservationsResponse",
        schemas=schemas, registry=registry,
    )

