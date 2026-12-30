"""Offline source-loading, allowlist, and SHA-256 manifest tests for GIS seed."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from database.seed.errors import ChecksumVerificationError, SourceLoadError
from database.seed.source import (
    ALLOWLIST_PATHS,
    PINNED_GIT_COMMIT,
    load_from_pinned_git,
    load_from_source_dir,
    load_manifest,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


def _pinned_commit_available() -> bool:
    proc = subprocess.run(
        ["git", "rev-parse", "--verify", f"{PINNED_GIT_COMMIT}^{{commit}}"],
        cwd=REPO_ROOT,
        capture_output=True,
        shell=False,
        check=False,
    )
    return proc.returncode == 0


def _stage_allowlisted_files_from_git(dest_dir: Path) -> None:
    manifest = load_manifest()
    for rel_path in ALLOWLIST_PATHS:
        raw = subprocess.check_output(
            ["git", "show", f"{PINNED_GIT_COMMIT}:{rel_path}"],
            cwd=REPO_ROOT,
            shell=False,
        )
        fname = manifest["allowlisted_files"][rel_path]["filename"]
        (dest_dir / fname).write_bytes(raw)
    meta_entry = manifest["metadata_file"]
    meta_raw = subprocess.check_output(
        ["git", "show", f"{PINNED_GIT_COMMIT}:{meta_entry['path']}"],
        cwd=REPO_ROOT,
        shell=False,
    )
    (dest_dir / meta_entry["filename"]).write_bytes(meta_raw)


def test_manifest_defines_exact_seven_allowlisted_files_and_hashes() -> None:
    manifest = load_manifest()
    assert manifest["pinned_commit"] == PINNED_GIT_COMMIT
    assert manifest["total_baseline_records"] == 123
    assert tuple(manifest["allowlisted_files"].keys()) == ALLOWLIST_PATHS
    for entry in manifest["allowlisted_files"].values():
        assert len(entry["sha256"]) == 64
        assert int(entry["bytes"]) > 0
        assert int(entry["expected_count"]) >= 1


def test_missing_or_unapproved_commit_is_rejected() -> None:
    with pytest.raises(SourceLoadError, match="Refusing unapproved Git commit"):
        load_from_pinned_git(commit="0000000000000000000000000000000000000000")

    manifest = load_manifest()
    fake_manifest = dict(manifest)
    fake_manifest["pinned_commit"] = "deadbeefdeadbeefdeadbeefdeadbeefdeadbeef"
    with pytest.raises(SourceLoadError, match="was not found"):
        load_from_pinned_git(
            commit="deadbeefdeadbeefdeadbeefdeadbeefdeadbeef",
            manifest=fake_manifest,
        )


@pytest.mark.skipif(
    not _pinned_commit_available(),
    reason="Pinned GIS commit ae4857a is not present in this clone.",
)
def test_pinned_git_source_loads_all_seven_files_and_verifies_checksums() -> None:
    bundle = load_from_pinned_git()
    assert bundle.source_mode == "git_pinned"
    assert bundle.source_identifier == PINNED_GIT_COMMIT
    assert bundle.dataset_version == "1.0.0"
    assert len(bundle.checksum_results) == 7
    assert all(c.verified for c in bundle.checksum_results)
    assert bundle.village["village_id"] == "V-001"
    assert len(bundle.nodes["features"]) == 34
    assert len(bundle.roads["features"]) == 48
    assert len(bundle.facilities["features"]) == 8
    assert len(bundle.landmarks["features"]) == 10
    assert len(bundle.residential_access["features"]) == 12
    assert len(bundle.observations["observations"]) == 10


@pytest.mark.skipif(
    not _pinned_commit_available(),
    reason="Pinned GIS commit ae4857a is not present in this clone.",
)
def test_source_dir_loading_excludes_unapproved_files_and_rejects_tampering(
    tmp_path: Path,
) -> None:
    _stage_allowlisted_files_from_git(tmp_path)

    # Drop excluded files that must NEVER enter the loaded bundle
    (tmp_path / "vehicle_profiles.json").write_text('{"bad": true}', encoding="utf-8")
    (tmp_path / "suitability_assessments.json").write_text('{"bad": true}', encoding="utf-8")
    (tmp_path / "extra_rogue.geojson").write_text('{"type": "FeatureCollection"}', encoding="utf-8")
    (tmp_path / "scenarios").mkdir()
    (tmp_path / "scenarios" / "normal.json").write_text('{"scenario_id": "SC-001"}', encoding="utf-8")

    bundle = load_from_source_dir(tmp_path)
    assert bundle.source_mode == "local_dir"
    assert len(bundle.checksum_results) == 7
    assert all(c.verified for c in bundle.checksum_results)

    # CRLF line-ending mismatch produces explicit CRLF diagnostic
    roads_path = tmp_path / "roads.geojson"
    orig_bytes = roads_path.read_bytes()
    roads_path.write_bytes(orig_bytes.replace(b"\n", b"\r\n"))
    with pytest.raises(ChecksumVerificationError, match="Windows CRLF"):
        load_from_source_dir(tmp_path)

    # Content tampering raises ChecksumVerificationError
    roads_path.write_bytes(orig_bytes + b" ")
    with pytest.raises(ChecksumVerificationError, match="Checksum mismatch"):
        load_from_source_dir(tmp_path)


def test_source_dir_rejects_missing_directory_and_path_traversal(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist"
    with pytest.raises(SourceLoadError, match="does not exist"):
        load_from_source_dir(missing)

    manifest = json.loads(json.dumps(load_manifest()))
    manifest["allowlisted_files"]["datasets/gis/synthetic/village.json"]["filename"] = "../escape.json"
    with pytest.raises(SourceLoadError, match="Unsafe allowlisted filename"):
        load_from_source_dir(tmp_path, manifest=manifest)


def test_crlf_diagnostic_and_checksum_mismatch_without_git(tmp_path: Path) -> None:
    # Self-contained checksum verification test independent of Git history
    lf_bytes = b'{"village_id": "V-001",\n "name": "Test"}\n'
    crlf_bytes = lf_bytes.replace(b"\n", b"\r\n")
    manifest = load_manifest()
    custom_manifest = json.loads(json.dumps(manifest))
    entry = custom_manifest["allowlisted_files"]["datasets/gis/synthetic/village.json"]
    entry["bytes"] = len(lf_bytes)
    entry["sha256"] = hashlib.sha256(lf_bytes).hexdigest()

    (tmp_path / "village.json").write_bytes(crlf_bytes)
    with pytest.raises(ChecksumVerificationError, match="Windows CRLF"):
        load_from_source_dir(tmp_path, manifest=custom_manifest)
