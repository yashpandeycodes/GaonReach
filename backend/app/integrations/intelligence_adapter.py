"""Typed in-process adapter and lazy provider factory for Member 3 AI intelligence.

This module isolates all imports from ``app.intelligence`` (owned by Member 3 on
``origin/yash`` / ``origin/main``) so FastAPI startup remains functional even when the
intelligence package has not yet been merged into the local working tree.
"""

from __future__ import annotations

import asyncio
import importlib
import logging
import os
import secrets
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Protocol

import anyio

from app.core.config import Settings
from app.core.exceptions import BadRequestError, ErrorCode, ServiceUnavailableError
from app.core.logging import LOGGER_NAME
from app.models.enums import (
    DataProvenance,
    HumanVerificationStatus,
    RoadCondition,
    SeverityLevel,
    VehicleCategory,
)
from app.schemas.ai import (
    VehicleSuitability,
    VehicleSuitabilityAssessment,
    VisionAnalysisResult,
    VoiceAnalysisResult,
)
from app.schemas.common import format_utc_timestamp, utc_now

logger = logging.getLogger(LOGGER_NAME)

_CONDITION_MAP: dict[str, RoadCondition] = {
    "normal": RoadCondition.NORMAL,
    "pothole": RoadCondition.POTHOLES,
    "potholes": RoadCondition.POTHOLES,
    "mud": RoadCondition.MUDDY,
    "muddy": RoadCondition.MUDDY,
    "waterlogging": RoadCondition.WATERLOGGING,
    "damaged": RoadCondition.DAMAGED,
    "damaged_surface": RoadCondition.DAMAGED,
    "erosion": RoadCondition.DAMAGED,
    "obstruction": RoadCondition.OBSTRUCTION,
    "narrow_passage": RoadCondition.OBSTRUCTION,
    "unpaved": RoadCondition.UNKNOWN,
    "uncertain": RoadCondition.UNKNOWN,
    "unknown": RoadCondition.UNKNOWN,
}

_SEVERITY_MAP: dict[str, SeverityLevel] = {
    "none": SeverityLevel.NONE,
    "low": SeverityLevel.LOW,
    "moderate": SeverityLevel.MODERATE,
    "high": SeverityLevel.HIGH,
    "critical": SeverityLevel.CRITICAL,
    "unknown": SeverityLevel.UNKNOWN,
}

_PASSABILITY_MAP: dict[str, VehicleSuitability] = {
    "suitable": "passable",
    "passable": "passable",
    "restricted": "caution",
    "caution": "caution",
    "unsuitable": "impassable",
    "impassable": "impassable",
    "unknown": "unknown",
}

_SOURCE_TO_PROVENANCE: dict[str, DataProvenance] = {
    "community_reported": DataProvenance.OBSERVED,
    "ai_inferred": DataProvenance.AI_INFERRED,
    "field_verified": DataProvenance.VERIFIED,
    "admin_reviewed": DataProvenance.OBSERVED,
    "system_derived": DataProvenance.AI_INFERRED,
    "observed": DataProvenance.OBSERVED,
    "verified": DataProvenance.VERIFIED,
    "simulated": DataProvenance.SIMULATED,
    "synthetic": DataProvenance.SYNTHETIC,
    "unknown": DataProvenance.UNKNOWN,
}

_LANGUAGE_MAP: dict[str, str] = {
    "hi": "hi",
    "en": "en",
    "hi_en": "hi-en",
    "other": "unknown",
    "unknown": "unknown",
}

_EXTENSION_BY_MIME: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "audio/wav": ".wav",
    "audio/mpeg": ".mp3",
    "audio/ogg": ".ogg",
    "audio/mp4": ".m4a",
    "audio/webm": ".webm",
}

_PROVIDER_UNAVAILABLE_CODES = frozenset(
    {
        "missing_api_key",
        "api_http_error",
        "api_network_error",
        "provider_error",
        "speech_provider_error",
        "not_implemented",
    }
)

_INVALID_INPUT_CODES = frozenset(
    {
        "missing_image_input",
        "image_not_found",
        "unsupported_file_type",
        "empty_image",
        "image_too_large",
        "corrupted_image",
        "mime_mismatch",
        "missing_audio_input",
        "audio_not_found",
        "unsupported_audio_format",
        "empty_audio",
        "audio_too_large",
        "corrupted_audio",
        "empty_report_text",
        "missing_transcript_for_extraction",
    }
)

_PASSABILITY_DISCLAIMER = (
    "Provisional decision-support estimate only; does not guarantee real-world road safety "
    "or vehicle clearance."
)


class IntelligenceProviderProtocol(Protocol):
    """Subset of Member 3 ``GaonReachIntelligenceService`` methods consumed by Backend."""

    def analyze_image(self, request: Any) -> Any: ...

    def transcribe_and_extract(
        self, request: Any, *, location: Any | None = None
    ) -> tuple[Any, Any]: ...

    def assess_vehicle_passability(self, request: Any) -> Any: ...

    def assess_evidence(self, request: Any) -> Any: ...


@dataclass(frozen=True, slots=True)
class LoadedIntelligenceBundle:
    """Isolated runtime handles for Member 3 intelligence schemas and service."""

    service: IntelligenceProviderProtocol
    schemas_module: Any
    source_branch: str = "app.intelligence (origin/yash / origin/main)"


def map_intelligence_condition(raw_label: Any) -> tuple[RoadCondition, bool]:
    """Translate Member 3 ``RoadConditionLabel`` into canonical ``RoadCondition``.

    Returns (mapped_condition, is_narrow_passage_hint).
    """
    value = _enum_or_str(raw_label).lower()
    if value == "narrow_passage":
        return RoadCondition.OBSTRUCTION, True
    return _CONDITION_MAP.get(value, RoadCondition.UNKNOWN), False


def map_intelligence_severity(raw_severity: Any) -> SeverityLevel:
    """Translate Member 3 ``SeverityLevel`` string/enum into backend canonical severity."""
    value = _enum_or_str(raw_severity).lower()
    return _SEVERITY_MAP.get(value, SeverityLevel.UNKNOWN)


def map_intelligence_passability(raw_status: Any) -> VehicleSuitability:
    """Translate Member 3 passability enum (``suitable|restricted|unsuitable|unknown``)
    to canonical backend ``suitability`` (``passable|caution|impassable|unknown``).
    """
    value = _enum_or_str(raw_status).lower()
    return _PASSABILITY_MAP.get(value, "unknown")


def map_vehicle_category_for_member3(
    vehicle: VehicleCategory,
    *,
    available_vehicle_values: set[str] | frozenset[str],
    allow_provisional_truck: bool,
) -> tuple[str | None, list[str]]:
    """Resolve canonical vehicle category to Member 3 ``VehicleType`` value without silent equivalence."""
    if vehicle.value in available_vehicle_values:
        return vehicle.value, []
    if vehicle == VehicleCategory.FIRE_TRUCK:
        if allow_provisional_truck and "truck" in available_vehicle_values:
            return (
                "truck",
                [
                    "Provisional demo mapping applied: Member 3 generic TRUCK profile "
                    "(min_width=3.5m, max_water_depth=30cm, allows_unpaved=false) is not an "
                    "operationally validated fire_truck clearance standard."
                ],
            )
        return (
            None,
            [
                "No dedicated fire_truck vehicle profile is configured in Member 3 intelligence; "
                "suitability remains 'unknown' rather than assuming generic truck clearance."
            ],
        )
    return (
        None,
        [f"Vehicle category '{vehicle.value}' is not supported by the loaded Member 3 profiles."],
    )


def _enum_or_str(val: Any) -> str:
    if val is None:
        return ""
    raw = getattr(val, "value", val)
    return str(raw).strip()


def _extract_error_codes(result_obj: Any) -> set[str]:
    errs = getattr(result_obj, "errors", None) or []
    codes: set[str] = set()
    for err in errs:
        code = getattr(err, "code", None) if not isinstance(err, Mapping) else err.get("code")
        if isinstance(code, str) and code:
            codes.add(code)
    return codes


def _raise_if_provider_failed(result_obj: Any, *, modality: str) -> None:
    status_val = _enum_or_str(getattr(result_obj, "status", "")).lower()
    codes = _extract_error_codes(result_obj)
    if codes & _PROVIDER_UNAVAILABLE_CODES or status_val == "not_implemented":
        raise ServiceUnavailableError(
            f"AI {modality} provider is unavailable or missing API credentials.",
            code=ErrorCode.AI_SERVICE_UNAVAILABLE,
        )
    if codes & _INVALID_INPUT_CODES:
        raise BadRequestError(
            f"Submitted {modality} media could not be processed by the AI analyzer."
        )
    if status_val == "failed":
        raise ServiceUnavailableError(
            f"AI {modality} analysis failed to complete.",
            code=ErrorCode.AI_SERVICE_UNAVAILABLE,
        )


def apply_ai_runtime_env(settings: Settings) -> None:
    """Populate expected Member 3 process env defaults from backend settings without logging secrets."""
    if settings.gemini_api_key is not None and not os.environ.get("GEMINI_API_KEY"):
        os.environ["GEMINI_API_KEY"] = settings.gemini_api_key.get_secret_value().strip()
    os.environ.setdefault("GAONREACH_VISION_MODEL", settings.gaonreach_vision_model)
    os.environ.setdefault(
        "GAONREACH_VISION_TIMEOUT_SECONDS", str(int(settings.gaonreach_vision_timeout_seconds))
    )
    os.environ.setdefault("GAONREACH_SPEECH_MODEL", settings.gaonreach_speech_model)
    os.environ.setdefault(
        "GAONREACH_SPEECH_TIMEOUT_SECONDS", str(int(settings.gaonreach_speech_timeout_seconds))
    )


def load_intelligence_bundle(settings: Settings) -> LoadedIntelligenceBundle:
    """Lazily import Member 3 ``app.intelligence`` or raise truthful 503 ``AI_SERVICE_UNAVAILABLE``."""
    try:
        intel_pkg = importlib.import_module("app.intelligence")
        schemas_mod = importlib.import_module("app.intelligence.schemas")
        service_cls = getattr(intel_pkg, "GaonReachIntelligenceService", None)
        if service_cls is None:
            raise ImportError("GaonReachIntelligenceService not exported by app.intelligence")
    except Exception as exc:
        logger.info(
            "Member 3 intelligence package is unavailable in runtime environment",
            extra={"event": "ai_module_unavailable", "error_type": type(exc).__name__},
        )
        raise ServiceUnavailableError(
            "AI intelligence module (backend/app/intelligence from origin/yash or origin/main) "
            "is not available in this backend runtime.",
            code=ErrorCode.AI_SERVICE_UNAVAILABLE,
        ) from None

    apply_ai_runtime_env(settings)
    service = service_cls()
    return LoadedIntelligenceBundle(service=service, schemas_module=schemas_mod)


async def run_blocking_bounded(
    func: Callable[..., Any],
    *args: Any,
    timeout_seconds: float,
    modality: str,
    **kwargs: Any,
) -> Any:
    """Execute synchronous Member 3 AI call on worker thread with strict timeout."""
    try:
        return await asyncio.wait_for(
            anyio.to_thread.run_sync(lambda: func(*args, **kwargs)),
            timeout=timeout_seconds,
        )
    except TimeoutError:
        logger.warning(
            "AI provider call timed out",
            extra={"event": "ai_provider_timeout", "modality": modality},
        )
        raise ServiceUnavailableError(
            f"AI {modality} analysis timed out after bounded limit.",
            code=ErrorCode.AI_SERVICE_UNAVAILABLE,
        ) from None


def invoke_with_temp_media(
    *,
    data: bytes,
    content_type: str,
    max_bytes: int,
    fn: Callable[[Path], Any],
) -> Any:
    """Write validated media bytes to a private temporary file, close descriptor, run, and delete.

    Member 3's ``ImageAnalysisRequest`` / ``SpeechTranscriptionRequest`` currently require
    local file paths rather than raw bytes. Closing the file handle before passing the path
    prevents Windows file-sharing locks and always removes the file in ``finally``.
    """
    if not data or len(data) > max_bytes:
        raise BadRequestError("Invalid media payload size for temporary AI staging.")
    ext = _EXTENSION_BY_MIME.get(content_type.lower())
    if ext is None:
        raise BadRequestError(f"Unsupported content_type {content_type!r} for AI processing.")

    with tempfile.TemporaryDirectory(prefix="gaonreach_ai_") as tmpdir:
        tmp_dir_path = Path(tmpdir)
        try:
            os.chmod(tmp_dir_path, 0o700)
        except OSError:
            pass
        filename = f"media_{secrets.token_hex(12)}{ext}"
        target = tmp_dir_path / filename
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            os.write(fd, data)
        finally:
            os.close(fd)
        try:
            return fn(target)
        finally:
            try:
                target.unlink(missing_ok=True)
            except OSError:
                pass


def normalize_vision_output(
    raw_result: Any,
    *,
    analysis_id: Any,
    analyzed_at: datetime | None = None,
) -> tuple[VisionAnalysisResult, dict[str, Any]]:
    """Normalize Member 3 ``ImageAnalysisResult`` into canonical Phase 0B vision response + DB JSON."""
    _raise_if_provider_failed(raw_result, modality="vision")

    primary_raw = getattr(raw_result, "primary_condition", None)
    detected_condition, is_narrow_hint = map_intelligence_condition(primary_raw)
    severity = map_intelligence_severity(getattr(raw_result, "overall_severity", None))

    raw_confidence = getattr(raw_result, "confidence", None)
    confidence = (
        max(0.0, min(1.0, float(raw_confidence)))
        if isinstance(raw_confidence, (int, float)) and not isinstance(raw_confidence, bool)
        else None
    )

    reasons = [str(x).strip() for x in (getattr(raw_result, "reasons", None) or []) if str(x).strip()]
    warnings = [str(x).strip() for x in (getattr(raw_result, "warnings", None) or []) if str(x).strip()]
    uncertainty_obj = getattr(raw_result, "uncertainty", None)
    unc_summary = str(getattr(uncertainty_obj, "summary", "") or "").strip()

    description_parts = reasons[:2]
    if is_narrow_hint:
        description_parts.append(
            "Model flagged a narrow passage constraint (mapped to canonical obstruction pending narrow_road extension)."
        )
    description = (
        " ".join(description_parts).strip()
        or f"AI vision detected {detected_condition.value} (requires human verification)."
    )

    limitations: list[str] = list(dict.fromkeys(warnings))
    if unc_summary and unc_summary not in limitations:
        limitations.append(unc_summary)
    if is_narrow_hint:
        limitations.append(
            "Detected narrow_passage signal mapped conservatively pending dedicated narrow_road workflow category."
        )
    if not limitations:
        limitations = [
            "AI vision inference cannot measure subsurface depth or guarantee passability; human review required."
        ]

    status_val = _enum_or_str(getattr(raw_result, "status", "uncertain")).lower()
    verification_status = "pending_review" if status_val in {"success", "partial"} else "unverified"
    ts = analyzed_at or getattr(raw_result, "timestamp", None) or utc_now()

    result = VisionAnalysisResult(
        analysis_id=analysis_id,
        detected_condition=detected_condition,
        severity=severity,
        description=description,
        confidence=confidence,
        provenance="ai_inferred",
        verification_status=verification_status,  # type: ignore[arg-type]
        requires_human_verification=True,
        limitations=limitations,
        analyzed_at=format_utc_timestamp(ts),
    )
    sanitized_db_payload: dict[str, Any] = {
        "detected_condition": result.detected_condition.value,
        "severity": result.severity.value,
        "description": result.description,
        "limitations": result.limitations,
        "verification_status": result.verification_status,
        "raw_primary_condition": _enum_or_str(primary_raw) or "unknown",
        "model_name": getattr(raw_result, "model_name", None),
    }
    return result, sanitized_db_payload


def _match_landmark(
    extracted_landmarks: Sequence[str],
    catalog: Sequence[Mapping[str, Any]],
) -> tuple[str | None, str | None]:
    for cand in extracted_landmarks:
        cleaned = str(cand).strip()
        if not cleaned:
            continue
        low = cleaned.lower()
        for row in catalog:
            names = [str(row.get("name", "")).strip().lower()]
            names.extend(str(a).strip().lower() for a in (row.get("local_aliases") or []))
            names.extend(str(a).strip().lower() for a in (row.get("hindi_aliases") or []))
            if any(n and (n == low or low in n or n in low) for n in names):
                return str(row["name"]), str(row["landmark_code"])
        return cleaned, None
    return None, None


def _map_vehicle_restriction_hint(raw_restrictions: Sequence[str]) -> VehicleCategory | None:
    joined = " ".join(str(x).lower() for x in raw_restrictions)
    if "fire" in joined:
        return VehicleCategory.FIRE_TRUCK
    if "ambulance" in joined:
        return VehicleCategory.AMBULANCE
    if "car" in joined or "four" in joined:
        return VehicleCategory.CAR
    if "two" in joined or "bike" in joined or "motorcycle" in joined:
        return VehicleCategory.TWO_WHEELER
    return None


def normalize_voice_output(
    *,
    speech_result: Any,
    extraction_result: Any,
    analysis_id: Any,
    landmark_catalog: Sequence[Mapping[str, Any]],
    analyzed_at: datetime | None = None,
) -> tuple[VoiceAnalysisResult, dict[str, Any]]:
    """Normalize Member 3 speech + extraction outputs cleanly without leaking into public layers."""
    _raise_if_provider_failed(speech_result, modality="voice")

    transcript_raw = getattr(speech_result, "transcript", None)
    if not isinstance(transcript_raw, str) or not transcript_raw.strip():
        raise ServiceUnavailableError(
            "Speech transcription returned no usable transcript; voice report remains unverified.",
            code=ErrorCode.AI_SERVICE_UNAVAILABLE,
        )

    lang_raw = _enum_or_str(getattr(speech_result, "detected_language", "unknown")).lower()
    language = _LANGUAGE_MAP.get(lang_raw, "unknown")

    condition_labels = list(getattr(extraction_result, "condition_labels", None) or [])
    first_cond = condition_labels[0] if condition_labels else "unknown"
    extracted_issue, is_narrow_hint = map_intelligence_condition(first_cond)

    landmarks_raw = [str(x) for x in (getattr(extraction_result, "landmarks", None) or [])]
    matched_name, matched_code = _match_landmark(landmarks_raw, landmark_catalog)

    time_refs = [str(x).strip() for x in (getattr(extraction_result, "time_references", None) or []) if str(x).strip()]
    time_ref = time_refs[0] if time_refs else None

    restrictions_raw = [str(x) for x in (getattr(extraction_result, "vehicle_restrictions", None) or [])]
    reported_restriction = _map_vehicle_restriction_hint(restrictions_raw)

    raw_conf = getattr(extraction_result, "confidence", None)
    if raw_conf is None:
        raw_conf = getattr(speech_result, "confidence", None)
    confidence = (
        max(0.0, min(1.0, float(raw_conf)))
        if isinstance(raw_conf, (int, float)) and not isinstance(raw_conf, bool)
        else None
    )

    limitations: list[str] = []
    for src in (
        getattr(speech_result, "warnings", None) or [],
        getattr(extraction_result, "warnings", None) or [],
        getattr(extraction_result, "uncertain_interpretations", None) or [],
    ):
        for item in src:
            s = str(item).strip()
            if s and s not in limitations:
                limitations.append(s)
    if is_narrow_hint:
        limitations.append(
            "Narrow passage signal mapped conservatively; verify physical clearance manually."
        )
    if bool(getattr(speech_result, "is_incomplete_or_unclear", False)):
        limitations.append("Audio recording flagged as incomplete or unclear.")
    if not limitations:
        limitations = [
            "Automated voice transcript and entity extraction require human confirmation before verification."
        ]

    status_val = _enum_or_str(getattr(speech_result, "status", "uncertain")).lower()
    verification_status = "pending_review" if status_val == "success" else "unverified"
    ts = analyzed_at or getattr(speech_result, "timestamp", None) or utc_now()

    result = VoiceAnalysisResult(
        analysis_id=analysis_id,
        transcript=transcript_raw.strip(),
        language=language,
        extracted_landmark=matched_name,
        extracted_landmark_id=matched_code,
        extracted_issue=extracted_issue,
        reported_vehicle_restriction=reported_restriction,
        time_reference=time_ref,
        confidence=confidence,
        provenance="ai_inferred",
        verification_status=verification_status,  # type: ignore[arg-type]
        requires_human_verification=True,
        extraction_limitations=limitations,
        analyzed_at=format_utc_timestamp(ts),
    )
    sanitized_db_payload: dict[str, Any] = {
        "detected_condition": result.extracted_issue.value,
        "severity": map_intelligence_severity(getattr(extraction_result, "severity", None)).value,
        "transcript": result.transcript,
        "language": result.language,
        "extracted_landmark": result.extracted_landmark,
        "extracted_landmark_id": result.extracted_landmark_id,
        "reported_vehicle_restriction": (
            result.reported_vehicle_restriction.value
            if result.reported_vehicle_restriction is not None
            else None
        ),
        "time_reference": result.time_reference,
        "extraction_limitations": result.extraction_limitations,
        "model_name": getattr(speech_result, "model_name", None),
    }
    return result, sanitized_db_payload


def normalize_passability_output(
    *,
    segment_code: str,
    vehicle: VehicleCategory,
    passability_result: Any | None,
    evidence_result: Any | None,
    dominant_condition: RoadCondition,
    evidence_references: list[str],
    latest_observed_at: datetime | None,
    highest_verification: HumanVerificationStatus,
    extra_notes: Sequence[str] = (),
) -> VehicleSuitabilityAssessment:
    """Normalize Member 3 passability + evidence evaluations into canonical contract output."""
    if passability_result is None:
        return VehicleSuitabilityAssessment(
            segment_id=segment_code,
            vehicle=vehicle,
            suitability="unknown",
            condition=dominant_condition,
            restriction_codes=["missing_vehicle_profile"],
            supporting_reasons=[
                "No validated profile/evidence assessment is available for the requested vehicle category."
            ],
            evidence_references=evidence_references,
            provenance=DataProvenance.AI_INFERRED,
            verification_status=highest_verification,
            freshness_status="unknown",
            evidence_timestamp=(
                format_utc_timestamp(latest_observed_at.astimezone(timezone.utc))
                if latest_observed_at is not None
                else None
            ),
            confidence=None,
            uncertainty_notes=list(extra_notes)
            or ["Unknown evidence or unconfigured profile never implies passability."],
            disclaimer=_PASSABILITY_DISCLAIMER,
        )

    suitability = map_intelligence_passability(getattr(passability_result, "passability", "unknown"))
    reasons = [str(r).strip() for r in (getattr(passability_result, "reasons", None) or []) if str(r).strip()]
    missing = [
        str(m).strip()
        for m in (getattr(passability_result, "missing_information", None) or [])
        if str(m).strip()
    ]
    warnings = [
        str(w).strip()
        for w in (getattr(passability_result, "warnings", None) or [])
        if str(w).strip()
    ]

    restriction_codes: list[str] = []
    if dominant_condition != RoadCondition.NORMAL and dominant_condition != RoadCondition.UNKNOWN:
        restriction_codes.append(f"condition:{dominant_condition.value}")
    if suitability in {"caution", "impassable"} and not restriction_codes:
        restriction_codes.append("physical_or_evidence_restriction")

    freshness_raw = (
        _enum_or_str(getattr(evidence_result, "freshness", "unknown")).lower()
        if evidence_result is not None
        else "unknown"
    )
    freshness = freshness_raw if freshness_raw in {"fresh", "aging", "stale", "unknown"} else "unknown"

    src_raw = _enum_or_str(getattr(passability_result, "source_type", "system_derived")).lower()
    provenance = _SOURCE_TO_PROVENANCE.get(src_raw, DataProvenance.AI_INFERRED)

    raw_conf = getattr(passability_result, "confidence", None)
    confidence = (
        max(0.0, min(1.0, float(raw_conf)))
        if isinstance(raw_conf, (int, float)) and not isinstance(raw_conf, bool)
        else None
    )

    notes = list(dict.fromkeys([*extra_notes, *missing, *warnings]))
    if not notes:
        notes = ["AI passability estimates require human verification before critical dispatch."]

    return VehicleSuitabilityAssessment(
        segment_id=segment_code,
        vehicle=vehicle,
        suitability=suitability,
        condition=dominant_condition,
        restriction_codes=restriction_codes,
        supporting_reasons=reasons or ["Assessed from authoritative village segment and evidence records."],
        evidence_references=evidence_references,
        provenance=provenance,
        verification_status=highest_verification,
        freshness_status=freshness,  # type: ignore[arg-type]
        evidence_timestamp=(
            format_utc_timestamp(latest_observed_at.astimezone(timezone.utc))
            if latest_observed_at is not None
            else None
        ),
        confidence=confidence,
        uncertainty_notes=notes,
        disclaimer=_PASSABILITY_DISCLAIMER,
    )
