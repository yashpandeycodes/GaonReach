"""Orchestrator and CLI entrypoint for deterministic GaonReach GIS baseline seeding."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from database.seed.errors import SeedError, SeedValidationError
from database.seed.mapping import PreparedSeedDataset, map_baseline_bundle
from database.seed.persistence import PersistenceSummary, apply_prepared_dataset
from database.seed.source import (
    PINNED_GIT_COMMIT,
    FileChecksumResult,
    load_from_pinned_git,
    load_from_source_dir,
)
from database.seed.validation import ValidationSummary, validate_baseline_bundle


@dataclass(frozen=True, slots=True)
class ImporterRunResult:
    """Structured execution report sanitized of credentials and household coordinates."""

    mode: str  # "dry_run" | "apply"
    dataset_version: str
    pinned_commit: str
    source_mechanism: str
    checksum_verified: bool
    checksum_results: tuple[FileChecksumResult, ...]
    village_code: str
    village_name: str
    crs: str
    table_counts: dict[str, int]
    total_records: int
    unique_uuid_count: int
    missing_references: int
    geometry_errors: int
    unknown_road_condition_count: int
    stale_observation_codes: tuple[str, ...]
    synthetic_provenance_verified: bool
    excluded_dataset_categories: tuple[str, ...]
    database_connection_attempted: bool
    database_writes_performed: bool
    persistence: PersistenceSummary | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


EXCLUDED_DATASET_CATEGORIES: tuple[str, ...] = (
    "vehicle_profiles",
    "suitability_assessments",
    "handover_candidates",
    "simulation_scenarios",
    "simulation_config",
    "processed_gis_artifacts",
    "routing_and_infrastructure_outputs",
)


def run_gis_importer(
    *,
    apply: bool = False,
    confirm: str | None = None,
    source_dir: Path | str | None = None,
    verify_checksums: bool = True,
) -> ImporterRunResult:
    """Execute offline validation/mapping (default) or explicit opt-in live import."""
    if source_dir is not None:
        bundle = load_from_source_dir(source_dir, verify_checksums=verify_checksums)
    else:
        bundle = load_from_pinned_git(
            commit=PINNED_GIT_COMMIT,
            verify_checksums=verify_checksums,
        )

    validation: ValidationSummary = validate_baseline_bundle(bundle, strict_baseline=True)
    prepared: PreparedSeedDataset = map_baseline_bundle(bundle)

    if apply:
        if confirm != prepared.village_code:
            raise SeedValidationError(
                f"Live execution requires exact '--confirm {prepared.village_code}' matching target village."
            )
        persistence_summary = apply_prepared_dataset(prepared)
        return ImporterRunResult(
            mode="apply",
            dataset_version=bundle.dataset_version,
            pinned_commit=PINNED_GIT_COMMIT,
            source_mechanism=bundle.source_mode,
            checksum_verified=all(c.verified for c in bundle.checksum_results),
            checksum_results=bundle.checksum_results,
            village_code=validation.village_code,
            village_name=validation.village_name,
            crs=validation.crs,
            table_counts=validation.table_counts,
            total_records=prepared.total_records,
            unique_uuid_count=prepared.unique_uuid_count,
            missing_references=validation.missing_references,
            geometry_errors=validation.geometry_errors,
            unknown_road_condition_count=validation.unknown_road_condition_count,
            stale_observation_codes=validation.stale_observation_codes,
            synthetic_provenance_verified=validation.synthetic_provenance_verified,
            excluded_dataset_categories=EXCLUDED_DATASET_CATEGORIES,
            database_connection_attempted=True,
            database_writes_performed=(persistence_summary.total_inserted > 0),
            persistence=persistence_summary,
        )

    return ImporterRunResult(
        mode="dry_run",
        dataset_version=bundle.dataset_version,
        pinned_commit=PINNED_GIT_COMMIT,
        source_mechanism=bundle.source_mode,
        checksum_verified=all(c.verified for c in bundle.checksum_results),
        checksum_results=bundle.checksum_results,
        village_code=validation.village_code,
        village_name=validation.village_name,
        crs=validation.crs,
        table_counts=validation.table_counts,
        total_records=prepared.total_records,
        unique_uuid_count=prepared.unique_uuid_count,
        missing_references=validation.missing_references,
        geometry_errors=validation.geometry_errors,
        unknown_road_condition_count=validation.unknown_road_condition_count,
        stale_observation_codes=validation.stale_observation_codes,
        synthetic_provenance_verified=validation.synthetic_provenance_verified,
        excluded_dataset_categories=EXCLUDED_DATASET_CATEGORIES,
        database_connection_attempted=False,
        database_writes_performed=False,
        persistence=None,
    )


def format_human_summary(result: ImporterRunResult) -> str:
    """Render a sanitized human-readable import report."""
    lines = [
        "=== GaonReach GIS Baseline Importer Report ===",
        f"Execution mode                : {result.mode}",
        f"Dataset version               : {result.dataset_version}",
        f"Pinned source commit          : {result.pinned_commit}",
        f"Source mechanism              : {result.source_mechanism}",
        f"Checksums verified            : {'YES' if result.checksum_verified else 'NO'} ({len(result.checksum_results)}/7 files)",
        f"Village                       : {result.village_name} ({result.village_code})",
        f"CRS                           : {result.crs}",
        "Per-table validated counts    :",
    ]
    for tbl, cnt in result.table_counts.items():
        lines.append(f"  - {tbl:<26}: {cnt}")
    lines.extend(
        [
            f"Total validated records       : {result.total_records}",
            f"Unique UUID count             : {result.unique_uuid_count}",
            f"Missing references            : {result.missing_references}",
            f"Geometry errors               : {result.geometry_errors}",
            f"Unknown road condition count  : {result.unknown_road_condition_count}",
            f"Stale observations preserved  : {', '.join(result.stale_observation_codes)}",
            f"Synthetic provenance verified : {'YES' if result.synthetic_provenance_verified else 'NO'}",
            f"Excluded dataset categories   : {', '.join(result.excluded_dataset_categories)}",
            f"Database connection attempted : {'YES' if result.database_connection_attempted else 'NO'}",
            f"Database writes performed     : {'YES' if result.database_writes_performed else 'NO'}",
        ]
    )
    if result.persistence is not None:
        lines.extend(
            [
                f"Persistence status            : {result.persistence.status}",
                f"Alembic revision              : {result.persistence.alembic_revision}",
                f"PostGIS schema                : {result.persistence.postgis_schema}",
                f"SSL active                    : {'YES' if result.persistence.ssl_active else 'NO'}",
                f"Planned / Inserted / Skipped / Conflicted: "
                f"{result.persistence.total_planned} / {result.persistence.total_inserted} / "
                f"{result.persistence.total_skipped} / {result.persistence.total_conflicted}",
            ]
        )
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m database.seed",
        description="GaonReach deterministic GIS baseline importer (offline dry-run by default).",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate checksums, geometry, FKs, and record mappings offline without DB access (default).",
    )
    mode_group.add_argument(
        "--apply",
        action="store_true",
        help="Explicitly opt into transactional live database import (requires --confirm V-001).",
    )
    parser.add_argument(
        "--confirm",
        type=str,
        default=None,
        help="Required confirmation village identifier (e.g. V-001) when --apply is set.",
    )
    parser.add_argument(
        "--source-dir",
        type=str,
        default=None,
        help="Optional local directory containing the 7 allowlisted baseline files.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON summary.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.apply and not args.confirm:
        parser.error("--apply requires --confirm <village_code> (e.g. --confirm V-001).")
    if not args.apply and args.confirm is not None:
        parser.error("--confirm may only be supplied together with --apply.")

    try:
        result = run_gis_importer(
            apply=bool(args.apply),
            confirm=args.confirm,
            source_dir=args.source_dir,
        )
    except SeedError as exc:
        if args.json:
            print(json.dumps({"status": "error", "error_type": type(exc).__name__, "message": str(exc)}, indent=2))
        else:
            print(f"ERROR [{type(exc).__name__}]: {exc}")
        return 1

    if args.json:
        print(json.dumps(result.to_dict(), indent=2, default=str))
    else:
        print(format_human_summary(result))
    return 0
