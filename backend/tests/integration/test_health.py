"""Runtime tests for GET /api/v1/health, documentation endpoints, and OpenAPI regression."""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

from unittest.mock import AsyncMock, patch

import yaml
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "contracts" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from app.core.config import Settings  # noqa: E402
from app.database.health import DatabaseCheckResult  # noqa: E402
from app.main import create_app  # noqa: E402
from validate_contracts import build_format_checker, load_schema_registry  # noqa: E402

UTC_Z_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$")


def test_health_endpoint_returns_truthful_contract_response(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200

    body = response.json()
    assert body["data"]["status"] == "ok"
    assert body["data"]["service"] == "GaonReach"
    assert body["data"]["version"] == "0.1.0"
    assert body["data"]["environment"] == "test"
    assert body["data"]["database_status"] == "unconfigured"
    assert UTC_Z_RE.match(body["data"]["timestamp"])
    assert UTC_Z_RE.match(body["meta"]["timestamp"])
    assert body["meta"]["request_id"] == response.headers["x-request-id"]


def test_health_reports_unavailable_when_database_check_fails() -> None:
    settings = Settings(
        _env_file=None,
        app_env="development",
        database_url="postgresql+psycopg://user:secret@localhost:5432/gaonreach",
    )
    app = create_app(settings=settings)
    with patch(
        "app.api.v1.endpoints.health.check_database_connectivity",
        new=AsyncMock(
            return_value=DatabaseCheckResult(
                status="unavailable", category="unavailable"
            )
        ),
    ):
        with TestClient(app) as c:
            resp = c.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    # Never report connected when real query fails; never leak credentials
    assert body["data"]["status"] == "degraded"
    assert body["data"]["database_status"] == "unavailable"
    assert "secret" not in resp.text


def test_health_response_validates_against_phase0b_openapi_schema(
    client: TestClient,
) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()

    openapi_raw = yaml.safe_load(
        (REPO_ROOT / "contracts" / "openapi.yaml").read_text(encoding="utf-8")
    )
    comp_schemas = openapi_raw["components"]["schemas"]
    health_response_schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "components": {"schemas": copy.deepcopy(comp_schemas)},
        **copy.deepcopy(comp_schemas["HealthResponse"]),
    }
    _, registry = load_schema_registry()
    validator = Draft202012Validator(
        health_response_schema,
        registry=registry,
        format_checker=build_format_checker(),
    )
    validator.validate(body)


def test_docs_redoc_and_runtime_openapi_expose_only_implemented_routes(
    client: TestClient,
) -> None:
    docs_resp = client.get("/docs")
    assert docs_resp.status_code == 200
    assert "text/html" in docs_resp.headers["content-type"]

    redoc_resp = client.get("/redoc")
    assert redoc_resp.status_code == 200
    assert "text/html" in redoc_resp.headers["content-type"]

    openapi_resp = client.get("/openapi.json")
    assert openapi_resp.status_code == 200
    spec = openapi_resp.json()
    assert spec["info"]["title"] == "GaonReach"
    assert spec["info"]["version"] == "0.1.0"
    expected_paths = sorted(
        [
            "/api/v1/health",
            "/api/v1/users/me",
            "/api/v1/villages",
            "/api/v1/villages/{id}",
            "/api/v1/villages/{id}/nodes",
            "/api/v1/villages/{id}/roads",
            "/api/v1/villages/{id}/facilities",
            "/api/v1/villages/{id}/landmarks",
            "/api/v1/villages/{id}/residential-access",
            "/api/v1/villages/{id}/observations",
            "/api/v1/reports/media",
            "/api/v1/reports",
            "/api/v1/reports/{id}",
            "/api/v1/reports/{id}/verify",
            "/api/v1/ai/vision",
            "/api/v1/ai/voice",
            "/api/v1/ai/passability",
            "/api/v1/routes/calculate",
            "/api/v1/routes/handover",
            "/api/v1/simulations/scenarios",
            "/api/v1/simulations/monsoon",
            "/api/v1/villages/{id}/bottlenecks",
            "/api/v1/villages/{id}/analytics",
        ]
    )
    assert sorted(spec["paths"].keys()) == expected_paths
    operation_count = sum(
        len([m for m in methods if m in {"get", "post", "put", "patch", "delete"}])
        for methods in spec["paths"].values()
    )
    assert operation_count == 24
    assert spec["paths"]["/api/v1/health"]["get"]["operationId"] == "getHealth"
    assert "security" not in spec["paths"]["/api/v1/health"]["get"]
    me_get = spec["paths"]["/api/v1/users/me"]["get"]
    assert me_get["operationId"] == "getCurrentUser"
    assert me_get["security"] == [{"BearerAuth": []}]
    assert spec["paths"]["/api/v1/villages/{id}/residential-access"]["get"]["security"] == [
        {"BearerAuth": []}
    ]
    assert spec["paths"]["/api/v1/reports/media"]["post"]["security"] == [{"BearerAuth": []}]
    assert spec["paths"]["/api/v1/reports"]["post"]["security"] == [{"BearerAuth": []}]
    assert spec["paths"]["/api/v1/reports"]["get"]["security"] == [{"BearerAuth": []}]
    assert spec["paths"]["/api/v1/reports/{id}"]["get"]["security"] == [{"BearerAuth": []}]
    assert spec["paths"]["/api/v1/reports/{id}/verify"]["post"]["security"] == [{"BearerAuth": []}]
    assert spec["paths"]["/api/v1/ai/vision"]["post"]["security"] == [{"BearerAuth": []}]
    assert spec["paths"]["/api/v1/ai/voice"]["post"]["security"] == [{"BearerAuth": []}]
    assert spec["paths"]["/api/v1/ai/passability"]["post"]["security"] == [{"BearerAuth": []}]
    assert spec["paths"]["/api/v1/villages/{id}/analytics"]["get"]["security"] == [
        {"BearerAuth": []}
    ]
    assert spec["components"]["securitySchemes"]["BearerAuth"]["scheme"] == "bearer"
    assert "SUPABASE_SECRET_KEY" not in openapi_resp.text
    assert "GEMINI_API_KEY" not in openapi_resp.text
