"""Read-only GIS baseline source loading and SHA-256 manifest verification."""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from database.seed.errors import ChecksumVerificationError, SourceLoadError

SEED_DIR = Path(__file__).resolve().parent
REPO_ROOT = SEED_DIR.parents[1]
DEFAULT_MANIFEST_PATH = SEED_DIR / "manifest.json"
PINNED_GIT_COMMIT = "ae4857a64e33fb9689e419a3f16b66e6cece632e"

ALLOWLIST_PATHS: tuple[str, ...] = (
    "datasets/gis/synthetic/village.json",
    "datasets/gis/synthetic/nodes.geojson",
    "datasets/gis/synthetic/roads.geojson",
    "datasets/gis/synthetic/facilities.geojson",
    "datasets/gis/synthetic/landmarks.geojson",
    "datasets/gis/synthetic/residential_access.geojson",
    "datasets/gis/synthetic/observations.json",
)


@dataclass(frozen=True, slots=True)
class FileChecksumResult:
    """Verified checksum record for a single allowlisted source file."""

    path: str
    table: str
    byte_count: int
    sha256: str
    verified: bool


@dataclass(frozen=True, slots=True)
class LoadedBaselineBundle:
    """In-memory raw parsed JSON documents and integrity metadata for the 7 allowlisted files."""

    source_mode: str
    source_identifier: str
    dataset_version: str
    checksum_results: tuple[FileChecksumResult, ...]
    dataset_metadata: dict[str, Any] | None
    village: dict[str, Any]
    nodes: dict[str, Any]
    roads: dict[str, Any]
    facilities: dict[str, Any]
    landmarks: dict[str, Any]
    residential_access: dict[str, Any]
    observations: dict[str, Any]


def load_manifest(manifest_path: Path | None = None) -> dict[str, Any]:
    """Load and return the canonical SHA-256 source manifest."""
    target = manifest_path or DEFAULT_MANIFEST_PATH
    if not target.is_file():
        raise SourceLoadError(f"Missing seed integrity manifest: {target.name}")
    try:
        return json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SourceLoadError(
            f"Failed to parse seed integrity manifest ({type(exc).__name__})."
        ) from None


def _verify_bytes_against_manifest(
    *,
    rel_path: str,
    raw_bytes: bytes,
    entry: dict[str, Any],
    verify_checksums: bool,
) -> FileChecksumResult:
    actual_bytes = len(raw_bytes)
    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    expected_bytes = int(entry["bytes"])
    expected_sha = str(entry["sha256"])

    if verify_checksums and (actual_sha != expected_sha or actual_bytes != expected_bytes):
        lf_normalized = raw_bytes.replace(b"\r\n", b"\n")
        lf_sha = hashlib.sha256(lf_normalized).hexdigest()
        if b"\r\n" in raw_bytes and lf_sha == expected_sha:
            raise ChecksumVerificationError(
                f"Checksum mismatch on '{rel_path}': file uses Windows CRLF line endings "
                f"(actual={actual_sha}, expected_LF={expected_sha}). "
                "Use default pinned Git source (`git show`) or check out LF bytes."
            )
        raise ChecksumVerificationError(
            f"Checksum mismatch on '{rel_path}': "
            f"expected sha256={expected_sha} ({expected_bytes} bytes), "
            f"got sha256={actual_sha} ({actual_bytes} bytes)."
        )

    return FileChecksumResult(
        path=rel_path,
        table=str(entry.get("table", "")),
        byte_count=actual_bytes,
        sha256=actual_sha,
        verified=(actual_sha == expected_sha and actual_bytes == expected_bytes),
    )


def _decode_json_bytes(rel_path: str, raw_bytes: bytes) -> dict[str, Any]:
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SourceLoadError(
            f"Invalid UTF-8 encoding in '{rel_path}' ({type(exc).__name__})."
        ) from None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SourceLoadError(
            f"Malformed JSON in '{rel_path}' at line {exc.lineno}, column {exc.colno}."
        ) from None
    if not isinstance(parsed, dict):
        raise SourceLoadError(
            f"Root JSON value in '{rel_path}' must be an object, got {type(parsed).__name__}."
        )
    return parsed


def _git_show_raw(commit: str, rel_path: str, *, repo_root: Path) -> bytes:
    try:
        proc = subprocess.run(
            ["git", "show", f"{commit}:{rel_path}"],
            cwd=repo_root,
            capture_output=True,
            shell=False,
            check=False,
        )
    except OSError as exc:
        raise SourceLoadError(
            f"Unable to invoke git while reading '{rel_path}' ({type(exc).__name__})."
        ) from None

    if proc.returncode != 0:
        raise SourceLoadError(
            f"Git object '{commit}:{rel_path}' could not be read. "
            "Verify the pinned commit exists locally without fetching or switching branches."
        )
    return proc.stdout


def load_from_pinned_git(
    *,
    commit: str = PINNED_GIT_COMMIT,
    manifest: dict[str, Any] | None = None,
    verify_checksums: bool = True,
    repo_root: Path = REPO_ROOT,
) -> LoadedBaselineBundle:
    """Read strictly the 7 allowlisted files from the pinned Git commit using raw bytes."""
    manifest_data = manifest if manifest is not None else load_manifest()
    pinned = str(manifest_data["pinned_commit"])
    if commit != pinned:
        raise SourceLoadError(
            f"Refusing unapproved Git commit '{commit}'; expected pinned commit '{pinned}'."
        )

    try:
        verify_proc = subprocess.run(
            ["git", "rev-parse", "--verify", f"{commit}^{{commit}}"],
            cwd=repo_root,
            capture_output=True,
            shell=False,
            check=False,
        )
    except OSError as exc:
        raise SourceLoadError(
            f"Unable to verify pinned commit via git ({type(exc).__name__})."
        ) from None

    if verify_proc.returncode != 0:
        raise SourceLoadError(
            f"Pinned GIS commit '{commit}' was not found in the local repository."
        )

    allowlisted = manifest_data["allowlisted_files"]
    if tuple(allowlisted.keys()) != ALLOWLIST_PATHS:
        raise SourceLoadError("Seed manifest allowlist does not match canonical 7-file baseline.")

    parsed_docs: dict[str, dict[str, Any]] = {}
    checksums: list[FileChecksumResult] = []
    for rel_path in ALLOWLIST_PATHS:
        raw = _git_show_raw(commit, rel_path, repo_root=repo_root)
        checksums.append(
            _verify_bytes_against_manifest(
                rel_path=rel_path,
                raw_bytes=raw,
                entry=allowlisted[rel_path],
                verify_checksums=verify_checksums,
            )
        )
        parsed_docs[rel_path] = _decode_json_bytes(rel_path, raw)

    meta_entry = manifest_data.get("metadata_file")
    dataset_metadata: dict[str, Any] | None = None
    dataset_version = str(manifest_data.get("dataset_version", "1.0.0"))
    if isinstance(meta_entry, dict):
        meta_path = str(meta_entry["path"])
        try:
            meta_raw = _git_show_raw(commit, meta_path, repo_root=repo_root)
            _verify_bytes_against_manifest(
                rel_path=meta_path,
                raw_bytes=meta_raw,
                entry=meta_entry,
                verify_checksums=verify_checksums,
            )
            dataset_metadata = _decode_json_bytes(meta_path, meta_raw)
            dataset_version = str(dataset_metadata.get("version", dataset_version))
        except SourceLoadError:
            dataset_metadata = None

    return LoadedBaselineBundle(
        source_mode="git_pinned",
        source_identifier=commit,
        dataset_version=dataset_version,
        checksum_results=tuple(checksums),
        dataset_metadata=dataset_metadata,
        village=parsed_docs["datasets/gis/synthetic/village.json"],
        nodes=parsed_docs["datasets/gis/synthetic/nodes.geojson"],
        roads=parsed_docs["datasets/gis/synthetic/roads.geojson"],
        facilities=parsed_docs["datasets/gis/synthetic/facilities.geojson"],
        landmarks=parsed_docs["datasets/gis/synthetic/landmarks.geojson"],
        residential_access=parsed_docs["datasets/gis/synthetic/residential_access.geojson"],
        observations=parsed_docs["datasets/gis/synthetic/observations.json"],
    )


def _safe_resolve_allowlisted_file(source_dir: Path, filename: str) -> Path:
    """Resolve only a strict single-segment allowlisted filename inside source_dir."""
    if "/" in filename or "\\" in filename or ".." in filename:
        raise SourceLoadError(f"Unsafe allowlisted filename rejected: {filename!r}")
    root_resolved = source_dir.resolve()
    candidate = source_dir / filename
    if candidate.is_symlink():
        raise SourceLoadError(
            f"Symlink redirection is not permitted for allowlisted dataset '{filename}'."
        )
    resolved = candidate.resolve()
    if resolved.parent != root_resolved or not resolved.is_file():
        raise SourceLoadError(
            f"Required allowlisted dataset file '{filename}' missing under {root_resolved.name}."
        )
    return resolved


def load_from_source_dir(
    source_dir: Path | str,
    *,
    manifest: dict[str, Any] | None = None,
    verify_checksums: bool = True,
) -> LoadedBaselineBundle:
    """Load strictly the 7 allowlisted files from an explicit local directory (no recursion)."""
    base_dir = Path(source_dir)
    if not base_dir.is_dir():
        raise SourceLoadError(f"Source directory does not exist: {base_dir}")

    manifest_data = manifest if manifest is not None else load_manifest()
    allowlisted = manifest_data["allowlisted_files"]

    parsed_docs: dict[str, dict[str, Any]] = {}
    checksums: list[FileChecksumResult] = []
    for rel_path in ALLOWLIST_PATHS:
        entry = allowlisted[rel_path]
        fname = str(entry["filename"])
        target = _safe_resolve_allowlisted_file(base_dir, fname)
        try:
            raw = target.read_bytes()
        except OSError as exc:
            raise SourceLoadError(
                f"Unable to read local dataset '{fname}' ({type(exc).__name__})."
            ) from None

        checksums.append(
            _verify_bytes_against_manifest(
                rel_path=rel_path,
                raw_bytes=raw,
                entry=entry,
                verify_checksums=verify_checksums,
            )
        )
        parsed_docs[rel_path] = _decode_json_bytes(rel_path, raw)

    dataset_metadata: dict[str, Any] | None = None
    dataset_version = str(manifest_data.get("dataset_version", "1.0.0"))
    meta_entry = manifest_data.get("metadata_file")
    if isinstance(meta_entry, dict):
        meta_fname = str(meta_entry["filename"])
        meta_path = base_dir / meta_fname
        if meta_path.exists() and not meta_path.is_symlink() and meta_path.is_file():
            meta_raw = meta_path.read_bytes()
            _verify_bytes_against_manifest(
                rel_path=str(meta_entry["path"]),
                raw_bytes=meta_raw,
                entry=meta_entry,
                verify_checksums=verify_checksums,
            )
            dataset_metadata = _decode_json_bytes(str(meta_entry["path"]), meta_raw)
            dataset_version = str(dataset_metadata.get("version", dataset_version))

    return LoadedBaselineBundle(
        source_mode="local_dir",
        source_identifier=str(base_dir.resolve()),
        dataset_version=dataset_version,
        checksum_results=tuple(checksums),
        dataset_metadata=dataset_metadata,
        village=parsed_docs["datasets/gis/synthetic/village.json"],
        nodes=parsed_docs["datasets/gis/synthetic/nodes.geojson"],
        roads=parsed_docs["datasets/gis/synthetic/roads.geojson"],
        facilities=parsed_docs["datasets/gis/synthetic/facilities.geojson"],
        landmarks=parsed_docs["datasets/gis/synthetic/landmarks.geojson"],
        residential_access=parsed_docs["datasets/gis/synthetic/residential_access.geojson"],
        observations=parsed_docs["datasets/gis/synthetic/observations.json"],
    )
