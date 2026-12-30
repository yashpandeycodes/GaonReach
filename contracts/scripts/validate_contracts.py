r"""Offline validator for GaonReach OpenAPI 3.1, JSON Schema Draft 2020-12, and examples.

Usage:
    .\backend\.venv\Scripts\python.exe contracts\scripts\validate_contracts.py
"""

from __future__ import annotations

import copy
import json
import re
import sys
import uuid
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import validate as validate_openapi
from openapi_spec_validator.readers import read_from_filename
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012
from rfc3339_validator import validate_rfc3339

CONTRACTS_DIR = Path(__file__).resolve().parents[1]
SCHEMAS_DIR = CONTRACTS_DIR / "schemas"
EXAMPLES_DIR = CONTRACTS_DIR / "examples"
OPENAPI_PATH = CONTRACTS_DIR / "openapi.yaml"
MANIFEST_PATH = EXAMPLES_DIR / "manifest.json"

REQUIRED_ENDPOINTS: tuple[tuple[str, str], ...] = (
    ("get", "/api/v1/health"),
    ("get", "/api/v1/users/me"),
    ("get", "/api/v1/villages"),
    ("get", "/api/v1/villages/{id}"),
    ("get", "/api/v1/villages/{id}/roads"),
    ("get", "/api/v1/villages/{id}/facilities"),
    ("get", "/api/v1/villages/{id}/landmarks"),
    ("post", "/api/v1/reports"),
    ("get", "/api/v1/reports"),
    ("get", "/api/v1/reports/{id}"),
    ("post", "/api/v1/reports/{id}/verify"),
    ("post", "/api/v1/ai/vision"),
    ("post", "/api/v1/ai/voice"),
    ("post", "/api/v1/ai/passability"),
    ("post", "/api/v1/routes/calculate"),
    ("post", "/api/v1/simulations/monsoon"),
    ("get", "/api/v1/villages/{id}/bottlenecks"),
    ("get", "/api/v1/villages/{id}/analytics"),
)

PROTECTED_OPERATIONS: tuple[tuple[str, str], ...] = (
    ("get", "/api/v1/users/me"),
    ("get", "/api/v1/villages/{id}/residential-access"),
    ("post", "/api/v1/reports/media"),
    ("post", "/api/v1/reports"),
    ("get", "/api/v1/reports"),
    ("get", "/api/v1/reports/{id}"),
    ("post", "/api/v1/reports/{id}/verify"),
    ("post", "/api/v1/ai/vision"),
    ("post", "/api/v1/ai/voice"),
    ("post", "/api/v1/ai/passability"),
    ("get", "/api/v1/villages/{id}/analytics"),
)


def build_format_checker() -> FormatChecker:
    """Create a Draft 2020-12 FormatChecker with strict date-time and uuid validation."""
    checker = FormatChecker()

    @checker.checks("date-time", ValueError)
    def _check_datetime(value: object) -> bool:
        if not isinstance(value, str):
            return True
        return bool(validate_rfc3339(value))

    @checker.checks("uuid", ValueError)
    def _check_uuid(value: object) -> bool:
        if not isinstance(value, str):
            return True
        uuid.UUID(value)
        return True

    return checker


def load_schema_registry() -> tuple[dict[str, dict[str, Any]], Registry]:
    """Load all local JSON Schemas into an offline referencing Registry."""
    schemas: dict[str, dict[str, Any]] = {}
    registry = Registry()

    for path in sorted(SCHEMAS_DIR.glob("*.schema.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(data)
        schemas[path.name] = data
        resource = Resource.from_contents(data, default_specification=DRAFT202012)
        schema_id = data.get("$id")
        if schema_id:
            registry = registry.with_resource(schema_id, resource)
        registry = registry.with_resource(path.name, resource)
        registry = registry.with_resource(path.as_uri(), resource)

    return schemas, registry


def resolve_schema_target(
    schemas: dict[str, dict[str, Any]],
    schema_name: str,
    pointer: str | None,
) -> dict[str, Any]:
    """Resolve either the root schema or a JSON pointer fragment inside it."""
    if schema_name not in schemas:
        raise KeyError(f"Unknown schema '{schema_name}'")
    base = schemas[schema_name]
    if not pointer:
        return base
    node: Any = base
    for part in pointer.lstrip("/").split("/"):
        node = node[part]
    target = copy.deepcopy(node)
    if "$defs" not in target and "$defs" in base:
        target["$defs"] = base["$defs"]
    if "$id" not in target and "$id" in base:
        target["$id"] = base["$id"]
    if "$schema" not in target and "$schema" in base:
        target["$schema"] = base["$schema"]
    return target


def validate_example_with_schema(
    instance: Any,
    schema_name: str,
    pointer: str | None = None,
    *,
    schemas: dict[str, dict[str, Any]] | None = None,
    registry: Registry | None = None,
) -> None:
    """Validate an instance against a local JSON Schema (raising on error)."""
    if schemas is None or registry is None:
        schemas, registry = load_schema_registry()
    target = resolve_schema_target(schemas, schema_name, pointer)
    validator = Draft202012Validator(
        target,
        registry=registry,
        format_checker=build_format_checker(),
    )
    validator.validate(instance)


def validate_openapi_spec() -> dict[str, Any]:
    """Parse and validate OpenAPI 3.1.0 specification and endpoint invariants."""
    raw = yaml.safe_load(OPENAPI_PATH.read_text(encoding="utf-8"))
    if raw.get("openapi") != "3.1.0":
        raise ValueError(f"Expected OpenAPI 3.1.0, found {raw.get('openapi')!r}")

    spec, spec_url = read_from_filename(str(OPENAPI_PATH.resolve()))
    validate_openapi(spec, base_uri=spec_url)

    paths: dict[str, Any] = spec.get("paths", {})
    comp_params: dict[str, Any] = spec.get("components", {}).get("parameters", {})

    def _resolve_param(param: dict[str, Any]) -> dict[str, Any]:
        ref = param.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/components/parameters/"):
            key = ref.split("/")[-1]
            if key not in comp_params:
                raise AssertionError(f"Unresolved parameter $ref: {ref}")
            return comp_params[key]
        return param

    for method, path in REQUIRED_ENDPOINTS:
        if path not in paths or method not in paths[path]:
            raise AssertionError(f"Missing required endpoint: {method.upper()} {path}")

    seen_operation_ids: set[str] = set()
    http_methods = {"get", "post", "put", "patch", "delete", "options", "head"}

    for path, path_item in paths.items():
        path_level_params = {
            resolved["name"]: resolved
            for p in path_item.get("parameters", [])
            if isinstance(p, dict)
            for resolved in [_resolve_param(p)]
            if resolved.get("in") == "path"
        }
        expected_path_vars = set(re.findall(r"\{([^}]+)\}", path))

        for method, operation in path_item.items():
            if method not in http_methods:
                continue
            op_id = operation.get("operationId")
            if not op_id:
                raise AssertionError(f"Missing operationId on {method.upper()} {path}")
            if op_id in seen_operation_ids:
                raise AssertionError(f"Duplicate operationId: {op_id}")
            seen_operation_ids.add(op_id)

            op_path_params = {
                resolved["name"]: resolved
                for p in operation.get("parameters", [])
                if isinstance(p, dict)
                for resolved in [_resolve_param(p)]
                if resolved.get("in") == "path"
            }
            declared_params = {**path_level_params, **op_path_params}
            if expected_path_vars != set(declared_params):
                raise AssertionError(
                    f"Path parameter mismatch on {method.upper()} {path}: "
                    f"expected {expected_path_vars}, found {set(declared_params)}"
                )
            for pname, pdef in declared_params.items():
                if pdef.get("required") is not True:
                    raise AssertionError(
                        f"Path parameter '{pname}' on {method.upper()} {path} must set required=true"
                    )

            if (method, path) in PROTECTED_OPERATIONS:
                if not operation.get("security"):
                    raise AssertionError(
                        f"Protected endpoint {method.upper()} {path} must declare security"
                    )

    return spec


def validate_all_examples(
    schemas: dict[str, dict[str, Any]],
    registry: Registry,
) -> list[str]:
    """Ensure every JSON example is mapped in manifest.json and passes validation."""
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    mappings = manifest.get("mappings", [])
    mapped_rel_paths: set[str] = set()

    for entry in mappings:
        rel_path = entry["example"]
        mapped_rel_paths.add(rel_path)
        ex_path = EXAMPLES_DIR / rel_path
        if not ex_path.is_file():
            raise FileNotFoundError(f"Mapped example does not exist: {ex_path}")
        payload = json.loads(ex_path.read_text(encoding="utf-8"))
        validate_example_with_schema(
            payload,
            entry["schema"],
            entry.get("pointer"),
            schemas=schemas,
            registry=registry,
        )

    actual_rel_paths = {
        p.relative_to(EXAMPLES_DIR).as_posix()
        for p in EXAMPLES_DIR.rglob("*.json")
        if p != MANIFEST_PATH
    }
    unmapped = actual_rel_paths - mapped_rel_paths
    if unmapped:
        raise AssertionError(f"Unmapped example JSON files found: {sorted(unmapped)}")

    return sorted(mapped_rel_paths)


def main() -> int:
    schemas, registry = load_schema_registry()
    spec = validate_openapi_spec()
    examples = validate_all_examples(schemas, registry)
    op_count = sum(
        1
        for path_item in spec["paths"].values()
        for method in path_item
        if method in {"get", "post", "put", "patch", "delete", "options", "head"}
    )
    print(
        f"Contract validation passed: OpenAPI {spec['openapi']} "
        f"({len(spec['paths'])} paths, {op_count} operations), "
        f"{len(schemas)} JSON schemas, {len(examples)} examples."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
