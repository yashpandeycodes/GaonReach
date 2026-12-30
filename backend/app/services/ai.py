"""Service-layer orchestration for Phase 6 Vision, Voice, and Passability AI endpoints."""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.exceptions import AppError, BadRequestError, ErrorCode, ServiceUnavailableError
from app.database.session import session_scope
from app.integrations.intelligence_adapter import (
    LoadedIntelligenceBundle,
    invoke_with_temp_media,
    load_intelligence_bundle,
    map_vehicle_category_for_member3,
    normalize_passability_output,
    normalize_vision_output,
    normalize_voice_output,
    run_blocking_bounded,
)
from app.integrations.supabase_storage import SupabaseStorageClient
from app.models.enums import (
    AIAnalysisStatus,
    AIAnalysisType,
    HumanVerificationStatus,
    MediaKind,
    RoadCondition,
)
from app.repositories.ai import AIRepository, AuthorizedMediaContext, PassabilityDBContext
from app.schemas.ai import (
    PassabilityRequest,
    VehicleSuitabilityAssessment,
    VisionAnalysisRequest,
    VisionAnalysisResult,
    VoiceAnalysisRequest,
    VoiceAnalysisResult,
)
from app.schemas.common import utc_now
from app.schemas.reports import MAX_MEDIA_SIZE_BYTES
from app.services.auth import AuthenticatedUser

_CONDITION_TO_M3: dict[str, str] = {
    "normal": "normal",
    "potholes": "pothole",
    "damaged": "damaged_surface",
    "muddy": "mud",
    "waterlogging": "waterlogging",
    "obstruction": "obstruction",
    "unknown": "unknown",
}

_VERIF_RANK: dict[HumanVerificationStatus, int] = {
    HumanVerificationStatus.CONFIRMED: 6,
    HumanVerificationStatus.DISPUTED: 5,
    HumanVerificationStatus.PENDING_REVIEW: 4,
    HumanVerificationStatus.COMMUNITY_REPORTED: 3,
    HumanVerificationStatus.SIMULATED_VERIFIED: 2,
    HumanVerificationStatus.UNVERIFIED: 1,
    HumanVerificationStatus.REJECTED: 0,
}

IntelligenceLoader = Callable[[Settings], LoadedIntelligenceBundle]


class AIService:
    """Orchestrates authorized private media fetch, bounded Member 3 calls, and persistence."""

    def __init__(
        self,
        *,
        settings: Settings,
        storage_client: SupabaseStorageClient | None = None,
        ai_repo: AIRepository | None = None,
        intelligence_loader: IntelligenceLoader | None = None,
    ) -> None:
        self._settings = settings
        self._storage = storage_client
        self._repo = ai_repo or AIRepository()
        self._load_intel = intelligence_loader or load_intelligence_bundle

    def _require_storage(self) -> SupabaseStorageClient:
        if self._storage is None or not self._storage.is_configured:
            raise ServiceUnavailableError(
                "Private media storage service is not configured for AI analysis.",
                code=ErrorCode.DATABASE_UNAVAILABLE,
            )
        return self._storage

    async def analyze_vision(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        user: AuthenticatedUser,
        payload: VisionAnalysisRequest,
    ) -> VisionAnalysisResult:
        """Analyze an authorized citizen report image with bounded latency and audit state."""
        if payload.media_id is None and payload.report_id is None:
            raise BadRequestError(
                "Direct client storage or filesystem paths are prohibited; supply an authorized media_id or report_id."
            )

        # Short session 1: authorize ownership/role and load metadata
        async with session_scope(session_factory) as db_session:
            media_ctx = await self._repo.resolve_authorized_media(
                db_session,
                user=user,
                village_code=payload.village_id,
                report_id=payload.report_id,
                media_id=payload.media_id,
                expected_media_type=MediaKind.IMAGE,
                expected_segment_code=payload.segment_id,
            )

        # Verify teammate AI module availability and private storage before state transition
        bundle = self._load_intel(self._settings)
        storage = self._require_storage()

        # Short session 2: acquire pending analysis guard and commit before I/O
        async with session_scope(session_factory) as db_session:
            analysis_id = await self._repo.begin_analysis(
                db_session,
                report_id=media_ctx.report_id,
                media_id=media_ctx.media_id,
                analysis_type=AIAnalysisType.VISION,
            )

        t0 = time.perf_counter()
        try:
            max_bytes = min(self._settings.media_max_size_bytes, MAX_MEDIA_SIZE_BYTES)
            media_bytes = await storage.download_object(
                object_path=media_ctx.storage_object_path,
                max_bytes=max_bytes,
            )
            result, sanitized_payload = await self._execute_vision_call(
                bundle=bundle,
                media_ctx=media_ctx,
                media_bytes=media_bytes,
                analysis_id=analysis_id,
            )
        except Exception as exc:
            await self._finalize_failure_safely(
                session_factory=session_factory,
                analysis_id=analysis_id,
                report_id=media_ctx.report_id,
                duration_ms=int((time.perf_counter() - t0) * 1000),
                exc=exc,
            )
            raise

        duration_ms = int((time.perf_counter() - t0) * 1000)
        async with session_scope(session_factory) as db_session:
            await self._repo.finalize_analysis(
                db_session,
                analysis_id=analysis_id,
                report_id=media_ctx.report_id,
                status=AIAnalysisStatus.COMPLETED,
                structured_payload=sanitized_payload,
                confidence=result.confidence,
                model_provider="google_gemini",
                model_version=sanitized_payload.get("model_name") or self._settings.gaonreach_vision_model,
                processing_duration_ms=duration_ms,
                failure_category=None,
                completed_at=utc_now(),
            )
        return result

    async def _execute_vision_call(
        self,
        *,
        bundle: LoadedIntelligenceBundle,
        media_ctx: AuthorizedMediaContext,
        media_bytes: bytes,
        analysis_id: uuid.UUID,
    ) -> tuple[VisionAnalysisResult, dict[str, Any]]:
        schemas = bundle.schemas_module
        req_cls = schemas.ImageAnalysisRequest
        geo_cls = schemas.GeoLocation

        def _invoke(temp_path: Any) -> Any:
            req = req_cls(
                report_id=str(media_ctx.report_id),
                image_path=str(temp_path),
                captured_at=media_ctx.observed_at,
                location=geo_cls(latitude=media_ctx.lat, longitude=media_ctx.lon),
            )
            return bundle.service.analyze_image(req)

        timeout_s = float(self._settings.gaonreach_vision_timeout_seconds) + 5.0
        raw_res = await run_blocking_bounded(
            invoke_with_temp_media,
            data=media_bytes,
            content_type=media_ctx.mime_type,
            max_bytes=MAX_MEDIA_SIZE_BYTES,
            fn=_invoke,
            timeout_seconds=timeout_s,
            modality="vision",
        )
        return normalize_vision_output(raw_res, analysis_id=analysis_id)

    async def analyze_voice(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        user: AuthenticatedUser,
        payload: VoiceAnalysisRequest,
    ) -> VoiceAnalysisResult:
        """Transcribe and extract structured entities from an authorized private voice upload."""
        if payload.media_id is None and payload.report_id is None:
            raise BadRequestError(
                "Direct client storage or filesystem paths are prohibited; supply an authorized media_id or report_id."
            )

        async with session_scope(session_factory) as db_session:
            media_ctx = await self._repo.resolve_authorized_media(
                db_session,
                user=user,
                village_code=payload.village_id,
                report_id=payload.report_id,
                media_id=payload.media_id,
                expected_media_type=MediaKind.VOICE,
            )
            landmarks = await self._repo.list_village_landmarks(
                db_session, village_id=media_ctx.village_id
            )

        bundle = self._load_intel(self._settings)
        storage = self._require_storage()

        async with session_scope(session_factory) as db_session:
            analysis_id = await self._repo.begin_analysis(
                db_session,
                report_id=media_ctx.report_id,
                media_id=media_ctx.media_id,
                analysis_type=AIAnalysisType.VOICE,
            )

        t0 = time.perf_counter()
        try:
            max_bytes = min(self._settings.media_max_size_bytes, MAX_MEDIA_SIZE_BYTES)
            media_bytes = await storage.download_object(
                object_path=media_ctx.storage_object_path,
                max_bytes=max_bytes,
            )
            result, sanitized_payload = await self._execute_voice_call(
                bundle=bundle,
                media_ctx=media_ctx,
                media_bytes=media_bytes,
                analysis_id=analysis_id,
                language_hint=payload.language_hint,
                landmark_catalog=landmarks,
            )
        except Exception as exc:
            await self._finalize_failure_safely(
                session_factory=session_factory,
                analysis_id=analysis_id,
                report_id=media_ctx.report_id,
                duration_ms=int((time.perf_counter() - t0) * 1000),
                exc=exc,
            )
            raise

        duration_ms = int((time.perf_counter() - t0) * 1000)
        async with session_scope(session_factory) as db_session:
            await self._repo.finalize_analysis(
                db_session,
                analysis_id=analysis_id,
                report_id=media_ctx.report_id,
                status=AIAnalysisStatus.COMPLETED,
                structured_payload=sanitized_payload,
                confidence=result.confidence,
                model_provider="google_gemini",
                model_version=sanitized_payload.get("model_name") or self._settings.gaonreach_speech_model,
                processing_duration_ms=duration_ms,
                failure_category=None,
                completed_at=utc_now(),
            )
        return result

    async def _execute_voice_call(
        self,
        *,
        bundle: LoadedIntelligenceBundle,
        media_ctx: AuthorizedMediaContext,
        media_bytes: bytes,
        analysis_id: uuid.UUID,
        language_hint: str | None,
        landmark_catalog: list[dict[str, Any]],
    ) -> tuple[VoiceAnalysisResult, dict[str, Any]]:
        schemas = bundle.schemas_module
        req_cls = schemas.SpeechTranscriptionRequest
        lang_enum = schemas.LanguageCode
        geo_cls = schemas.GeoLocation

        hint_val = (language_hint or "unknown").strip().lower().replace("-", "_")
        try:
            lang_member = lang_enum(hint_val)
        except ValueError:
            lang_member = lang_enum.UNKNOWN

        def _invoke(temp_path: Any) -> Any:
            req = req_cls(
                report_id=str(media_ctx.report_id),
                audio_path=str(temp_path),
                language_hint=lang_member,
                recorded_at=media_ctx.observed_at,
            )
            loc = geo_cls(latitude=media_ctx.lat, longitude=media_ctx.lon)
            return bundle.service.transcribe_and_extract(req, location=loc)

        timeout_s = float(self._settings.gaonreach_speech_timeout_seconds) + 5.0
        speech_res, extraction_res = await run_blocking_bounded(
            invoke_with_temp_media,
            data=media_bytes,
            content_type=media_ctx.mime_type,
            max_bytes=MAX_MEDIA_SIZE_BYTES,
            fn=_invoke,
            timeout_seconds=timeout_s,
            modality="voice",
        )
        return normalize_voice_output(
            speech_result=speech_res,
            extraction_result=extraction_res,
            analysis_id=analysis_id,
            landmark_catalog=landmark_catalog,
        )

    async def estimate_passability(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        payload: PassabilityRequest,
    ) -> VehicleSuitabilityAssessment:
        """Estimate vehicle-specific passability using authoritative segment + evidence records."""
        async with session_scope(session_factory) as db_session:
            ctx = await self._repo.load_passability_context(
                db_session,
                village_code=payload.village_id,
                segment_code=payload.segment_id,
                observation_codes=payload.observation_ids,
                report_ids=payload.report_ids,
            )

        bundle = self._load_intel(self._settings)
        t0 = time.perf_counter()
        assessment = await run_blocking_bounded(
            self._run_passability_sync,
            bundle=bundle,
            ctx=ctx,
            payload=payload,
            timeout_seconds=10.0,
            modality="passability",
        )
        duration_ms = int((time.perf_counter() - t0) * 1000)

        if payload.report_ids:
            async with session_scope(session_factory) as db_session:
                await self._repo.record_passability_analysis(
                    db_session,
                    report_id=payload.report_ids[0],
                    assessment=assessment.model_dump(mode="json"),
                    confidence=assessment.confidence,
                    duration_ms=duration_ms,
                    completed_at=utc_now(),
                )
        return assessment

    def _run_passability_sync(
        self,
        *,
        bundle: LoadedIntelligenceBundle,
        ctx: PassabilityDBContext,
        payload: PassabilityRequest,
    ) -> VehicleSuitabilityAssessment:
        schemas = bundle.schemas_module
        available_vehicles = {m.value for m in schemas.VehicleType}
        mapped_veh_value, profile_notes = map_vehicle_category_for_member3(
            payload.vehicle,
            available_vehicle_values=available_vehicles,
            allow_provisional_truck=self._settings.fire_truck_allow_provisional_profile,
        )

        # Collect dominant evidence conditions & verification state strictly from DB records
        observed_conditions_str: list[str] = []
        evidence_refs: list[str] = []
        ev_items: list[Any] = []
        verif_candidates: list[HumanVerificationStatus] = []
        timestamps: list[datetime] = []

        for obs in ctx.observations:
            cond = str(obs["condition"])
            if cond not in observed_conditions_str and cond != RoadCondition.UNKNOWN.value:
                observed_conditions_str.append(cond)
            if obs["observation_code"]:
                evidence_refs.append(str(obs["observation_code"]))
            verif_candidates.append(HumanVerificationStatus(obs["verification_status"]))
            if obs["observed_at"] is not None:
                timestamps.append(obs["observed_at"])
            ev_items.append(
                schemas.EvidenceItem(
                    evidence_id=str(obs["observation_code"] or ctx.segment_code),
                    source_type=self._map_provenance_to_source_type(schemas.SourceType, obs["provenance"]),
                    observed_at=obs["observed_at"],
                    condition_labels=[schemas.RoadConditionLabel(_CONDITION_TO_M3.get(cond, "unknown"))],
                    severity=schemas.SeverityLevel(str(obs["severity"])),
                    confidence=obs["confidence"],
                )
            )

        for rep in ctx.reports:
            evidence_refs.append(f"report:{rep['id']}")
            verif_candidates.append(HumanVerificationStatus(rep["verification_status"]))
            if rep["observed_at"] is not None:
                timestamps.append(rep["observed_at"])
            cond = str(rep["condition"])
            if cond not in observed_conditions_str and cond != RoadCondition.UNKNOWN.value:
                observed_conditions_str.append(cond)
            ev_items.append(
                schemas.EvidenceItem(
                    evidence_id=f"report:{rep['id']}",
                    source_type=schemas.SourceType.COMMUNITY_REPORTED,
                    observed_at=rep["observed_at"],
                    condition_labels=[schemas.RoadConditionLabel(_CONDITION_TO_M3.get(cond, "unknown"))],
                )
            )

        if not observed_conditions_str and ctx.baseline_condition != RoadCondition.UNKNOWN.value:
            observed_conditions_str.append(ctx.baseline_condition)
        dominant_condition = (
            RoadCondition(observed_conditions_str[0])
            if observed_conditions_str
            else RoadCondition.UNKNOWN
        )

        highest_verif = (
            max(verif_candidates, key=lambda v: _VERIF_RANK.get(v, 0))
            if verif_candidates
            else HumanVerificationStatus.UNVERIFIED
        )
        latest_ts = max(timestamps) if timestamps else None
        now_dt = datetime.now(timezone.utc)

        evidence_res = (
            bundle.service.assess_evidence(
                schemas.EvidenceAssessmentRequest(
                    road_segment_id=ctx.segment_code,
                    items=ev_items,
                    reference_time=now_dt,
                )
            )
            if ev_items
            else None
        )

        if mapped_veh_value is None:
            return normalize_passability_output(
                segment_code=ctx.segment_code,
                vehicle=payload.vehicle,
                passability_result=None,
                evidence_result=evidence_res,
                dominant_condition=dominant_condition,
                evidence_references=evidence_refs,
                latest_observed_at=latest_ts,
                highest_verification=highest_verif,
                extra_notes=profile_notes,
            )

        m3_conds = [
            schemas.RoadConditionLabel(_CONDITION_TO_M3.get(c, "unknown"))
            for c in observed_conditions_str
        ]
        m3_req = schemas.VehiclePassabilityRequest(
            road_segment_id=ctx.segment_code,
            vehicle_type=schemas.VehicleType(mapped_veh_value),
            observed_conditions=m3_conds,
            severity=schemas.SeverityLevel(
                str(ctx.observations[0]["severity"]) if ctx.observations else "unknown"
            ),
            road_surface=ctx.surface,
            road_width_meters=ctx.width_m,
            has_obstruction=(
                True
                if ctx.is_closed_confirmed or dominant_condition == RoadCondition.OBSTRUCTION
                else None
            ),
            evidence_freshness=(
                evidence_res.freshness if evidence_res is not None else schemas.EvidenceFreshness.UNKNOWN
            ),
            evidence_confidence=evidence_res.confidence if evidence_res is not None else None,
            has_field_verification=(highest_verif == HumanVerificationStatus.CONFIRMED),
            has_conflicting_evidence=bool(evidence_res.has_conflict) if evidence_res else False,
        )
        passability_res = bundle.service.assess_vehicle_passability(m3_req)
        return normalize_passability_output(
            segment_code=ctx.segment_code,
            vehicle=payload.vehicle,
            passability_result=passability_res,
            evidence_result=evidence_res,
            dominant_condition=dominant_condition,
            evidence_references=evidence_refs,
            latest_observed_at=latest_ts,
            highest_verification=highest_verif,
            extra_notes=profile_notes,
        )

    @staticmethod
    def _map_provenance_to_source_type(source_cls: Any, provenance: str) -> Any:
        mapping = {
            "observed": source_cls.COMMUNITY_REPORTED,
            "ai_inferred": source_cls.AI_INFERRED,
            "verified": source_cls.FIELD_VERIFIED,
            "simulated": source_cls.SYSTEM_DERIVED,
            "synthetic": source_cls.SYSTEM_DERIVED,
        }
        return mapping.get(provenance, source_cls.COMMUNITY_REPORTED)

    async def _finalize_failure_safely(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        analysis_id: uuid.UUID,
        report_id: uuid.UUID,
        duration_ms: int,
        exc: Exception,
    ) -> None:
        final_status = (
            AIAnalysisStatus.UNAVAILABLE
            if isinstance(exc, ServiceUnavailableError)
            else AIAnalysisStatus.FAILED
        )
        category = exc.code.value if isinstance(exc, AppError) else type(exc).__name__
        try:
            async with session_scope(session_factory) as err_session:
                await self._repo.finalize_analysis(
                    err_session,
                    analysis_id=analysis_id,
                    report_id=report_id,
                    status=final_status,
                    structured_payload=None,
                    confidence=None,
                    model_provider="google_gemini",
                    model_version=None,
                    processing_duration_ms=duration_ms,
                    failure_category=category,
                    completed_at=utc_now(),
                )
        except Exception:
            pass
