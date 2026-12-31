"""Infrastructure bottleneck and village administration analytics endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from app.api.dependencies.auth import require_administrator
from app.api.v1.endpoints.routing import _resolve_optional_caller
from app.core.config import Settings, get_settings
from app.core.exceptions import ErrorCode, ServiceUnavailableError
from app.schemas.analytics import AnalyticsResponse, BottleneckResponse
from app.schemas.common import build_response_meta
from app.schemas.errors import ErrorResponse
from app.schemas.villages import SCENARIO_ID_PATTERN, VILLAGE_ID_PATTERN
from app.services.analytics import AnalyticsService
from app.services.auth import AuthenticatedUser

router = APIRouter(tags=["Analytics"])

VillageIdParam = Annotated[
    str,
    Path(pattern=VILLAGE_ID_PATTERN, description="Stable village identifier (e.g. V-001)."),
]


def _resolve_service(request: Request) -> tuple[AnalyticsService, Any]:
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    session_factory = getattr(request.app.state, "db_sessionmaker", None)
    if session_factory is None:
        raise ServiceUnavailableError(
            "Database session is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )
    return AnalyticsService(settings=settings), session_factory


@router.get(
    "/villages/{id}/bottlenecks",
    operation_id="getVillageBottlenecks",
    summary="Identify village connectivity bottlenecks",
    description=(
        "Compute structural bridge segments, articulation junctions, and facility isolations via "
        "Member 4 InfrastructureEngine. Public callers receive aggregate counts and redacted non-synthetic nodes."
    ),
    response_model=BottleneckResponse,
    responses={
        401: {"description": "Invalid credentials supplied.", "model": ErrorResponse},
        403: {"description": "Forbidden access.", "model": ErrorResponse},
        404: {"description": "Village or scenario not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "Routing infrastructure engine or database unavailable.", "model": ErrorResponse},
    },
)
async def get_village_bottlenecks(
    request: Request,
    response: Response,
    id: VillageIdParam,
    scenario_id: Annotated[str | None, Query(pattern=SCENARIO_ID_PATTERN)] = None,
) -> BottleneckResponse:
    service, session_factory = _resolve_service(request)
    caller, _had_auth = await _resolve_optional_caller(request, session_factory=session_factory)
    result, is_sensitive = await service.get_village_bottlenecks(
        session_factory=session_factory,
        village_code=id,
        scenario_id=scenario_id,
        caller=caller,
    )
    if is_sensitive:
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return BottleneckResponse(data=result, meta=build_response_meta(request))


@router.get(
    "/villages/{id}/analytics",
    operation_id="getVillageAnalytics",
    summary="Retrieve Panchayat administration analytics",
    description=(
        "Aggregate village road conditions, citizen report workflow states, observation freshness, "
        "and Member 4 bottleneck/facility accessibility metrics. Restricted to active administrators."
    ),
    response_model=AnalyticsResponse,
    responses={
        401: {"description": "Missing or invalid Bearer token.", "model": ErrorResponse},
        403: {"description": "Caller is not an active administrator.", "model": ErrorResponse},
        404: {"description": "Village not found.", "model": ErrorResponse},
        422: {"description": "Validation error.", "model": ErrorResponse},
        503: {"description": "Routing infrastructure engine or database unavailable.", "model": ErrorResponse},
    },
)
async def get_village_analytics(
    request: Request,
    response: Response,
    id: VillageIdParam,
    _administrator: AuthenticatedUser = Depends(require_administrator),
) -> AnalyticsResponse:
    service, session_factory = _resolve_service(request)
    result = await service.get_village_analytics(
        session_factory=session_factory,
        village_code=id,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return AnalyticsResponse(data=result, meta=build_response_meta(request))


@router.get(
    "/live-analytics/summary",
    operation_id="getLiveAnalyticsSummary",
    summary="Public non-PII live database analytics summary",
    description=(
        "Returns aggregate counts directly from Supabase PostgreSQL across villages, "
        "road segments, facilities, and citizen reports without exposing personal data."
    ),
)
async def get_live_analytics_summary(request: Request) -> dict[str, Any]:
    """Query live Supabase/PostGIS aggregate metrics for the analytics dashboard."""
    from datetime import datetime, timezone
    from sqlalchemy import text

    session_factory = getattr(request.app.state, "db_sessionmaker", None)
    if session_factory is None:
        raise ServiceUnavailableError(
            "Database session is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )

    async with session_factory() as session:
        counts_row = (
            await session.execute(
                text(
                    """
                    SELECT
                        (SELECT COUNT(*) FROM villages) AS villages_count,
                        (SELECT COUNT(*) FROM road_segments) AS segments_count,
                        (SELECT COUNT(*) FROM road_segments WHERE waterlogging_prone = true) AS flood_prone_count,
                        (SELECT COUNT(*) FROM road_segments WHERE is_bridge = true) AS bridge_count,
                        (SELECT COUNT(*) FROM facilities) AS facilities_count,
                        (SELECT COUNT(*) FROM reports) AS reports_count,
                        (SELECT COUNT(*) FROM reports WHERE workflow_status IN ('submitted', 'pending_verification', 'ai_analyzing')) AS pending_reports_count,
                        (SELECT COUNT(*) FROM reports WHERE verification_status IN ('confirmed', 'verified')) AS verified_reports_count
                    """
                )
            )
        ).mappings().one()

        cond_rows = (
            await session.execute(
                text(
                    """
                    SELECT COALESCE(baseline_condition, 'unknown') AS name, COUNT(*)::int AS value
                    FROM road_segments
                    GROUP BY baseline_condition
                    ORDER BY value DESC
                    """
                )
            )
        ).mappings().all()

        surface_rows = (
            await session.execute(
                text(
                    """
                    SELECT COALESCE(surface, 'unknown') AS name, COUNT(*)::int AS value
                    FROM road_segments
                    GROUP BY surface
                    ORDER BY value DESC
                    """
                )
            )
        ).mappings().all()

        cat_rows = (
            await session.execute(
                text(
                    """
                    SELECT COALESCE(issue_category, 'unknown') AS name, COUNT(*)::int AS value
                    FROM reports
                    GROUP BY issue_category
                    ORDER BY value DESC
                    """
                )
            )
        ).mappings().all()

        ver_rows = (
            await session.execute(
                text(
                    """
                    SELECT COALESCE(verification_status, 'unverified') AS name, COUNT(*)::int AS value
                    FROM reports
                    GROUP BY verification_status
                    ORDER BY value DESC
                    """
                )
            )
        ).mappings().all()

        village_rows = (
            await session.execute(
                text(
                    """
                    SELECT
                        v.village_code AS id,
                        v.name AS name,
                        COUNT(DISTINCT rs.id)::int AS segment_count,
                        COUNT(DISTINCT rs.id) FILTER (WHERE rs.baseline_condition = 'normal')::int AS good_count,
                        COUNT(DISTINCT rs.id) FILTER (WHERE rs.baseline_condition IN ('potholes', 'damaged', 'muddy')) AS warning_count,
                        COUNT(DISTINCT rs.id) FILTER (WHERE rs.baseline_condition IN ('waterlogging', 'obstruction')) AS critical_count,
                        COUNT(DISTINCT rs.id) FILTER (WHERE rs.baseline_condition = 'unknown' OR rs.baseline_condition IS NULL) AS unknown_count,
                        COUNT(DISTINCT r.id)::int AS report_count
                    FROM villages v
                    LEFT JOIN road_segments rs ON rs.village_id = v.id
                    LEFT JOIN reports r ON r.village_id = v.id
                    GROUP BY v.id, v.village_code, v.name
                    ORDER BY segment_count DESC
                    LIMIT 20
                    """
                )
            )
        ).mappings().all()

        trend_rows = (
            await session.execute(
                text(
                    """
                    SELECT TO_CHAR(DATE_TRUNC('day', observed_at), 'YYYY-MM-DD') AS day, COUNT(*)::int AS reports
                    FROM reports
                    GROUP BY 1
                    ORDER BY 1 ASC
                    LIMIT 30
                    """
                )
            )
        ).mappings().all()

    return {
        "data": {
            "source": "live_supabase_postgis",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "totals": {
                "villages": int(counts_row["villages_count"]),
                "road_segments": int(counts_row["segments_count"]),
                "flood_prone_segments": int(counts_row["flood_prone_count"]),
                "bridges": int(counts_row["bridge_count"]),
                "facilities": int(counts_row["facilities_count"]),
                "reports": int(counts_row["reports_count"]),
                "pending_reports": int(counts_row["pending_reports_count"]),
                "verified_reports": int(counts_row["verified_reports_count"]),
            },
            "condition_distribution": [dict(r) for r in cond_rows],
            "surface_distribution": [dict(r) for r in surface_rows],
            "report_categories": [dict(r) for r in cat_rows],
            "verification_outcomes": [dict(r) for r in ver_rows],
            "villages": [dict(r) for r in village_rows],
            "report_trend": [dict(r) for r in trend_rows],
        },
        "meta": build_response_meta(request),
    }


@router.get(
    "/live-media/{filename}",
    operation_id="getLiveReportMedia",
    summary="Serve a persisted citizen road photograph from Supabase Storage or local disk",
)
async def get_live_report_media(filename: str, request: Request) -> Response:
    """Serve uploaded road photos from Supabase Storage (persistent) with local disk fallback."""
    import re
    from pathlib import Path
    import httpx
    from fastapi import HTTPException
    from fastapi.responses import FileResponse, Response as FastAPIResponse

    if not re.fullmatch(r"[a-f0-9-]{36}\.(jpg|jpeg|png|webp)", filename):
        raise HTTPException(status_code=400, detail="Invalid media filename.")

    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    if settings.is_storage_configured and settings.supabase_url and settings.supabase_secret_key:
        secret = settings.supabase_secret_key.get_secret_value().strip()
        headers = {"apikey": secret}
        if secret.startswith("eyJ") and secret.count(".") == 2:
            headers["Authorization"] = f"Bearer {secret}"
        bucket = settings.supabase_storage_bucket
        obj_url = f"{str(settings.supabase_url).rstrip('/')}/storage/v1/object/{bucket}/live-reports/{filename}"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.get(obj_url, headers=headers)
            if r.status_code == 200:
                ext = filename.rsplit(".", 1)[-1]
                mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
                return FastAPIResponse(content=r.content, media_type=r.headers.get("content-type", mime))
        except Exception:
            pass

    uploads_dir = (Path(__file__).resolve().parents[4] / "media" / "uploads").resolve()
    target = (uploads_dir / filename).resolve()
    if target.parent != uploads_dir or not target.is_file():
        raise HTTPException(status_code=404, detail="Photo not found.")

    return FileResponse(path=str(target))


@router.get(
    "/live-reports",
    operation_id="listLiveReports",
    summary="List live citizen road reports from Supabase",
)
async def list_live_reports(request: Request) -> dict[str, Any]:
    """Return active citizen road reports with village metadata, coordinates, and attached photos."""
    from sqlalchemy import text

    session_factory = getattr(request.app.state, "db_sessionmaker", None)
    if session_factory is None:
        raise ServiceUnavailableError(
            "Database session is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )

    async with session_factory() as session:
        rows = (
            await session.execute(
                text(
                    """
                    SELECT
                        r.id::text AS id,
                        v.village_code,
                        v.name AS village_name,
                        v.state AS village_state,
                        r.issue_category,
                        r.description,
                        r.landmark_text,
                        r.workflow_status,
                        r.ai_analysis_status,
                        r.verification_status,
                        r.observed_at,
                        ST_X(r.gps_geom) AS lon,
                        ST_Y(r.gps_geom) AS lat,
                        rm.storage_bucket AS media_bucket,
                        rm.storage_object_path AS media_path
                    FROM reports r
                    JOIN villages v ON v.id = r.village_id
                    LEFT JOIN LATERAL (
                        SELECT storage_bucket, storage_object_path
                        FROM report_media
                        WHERE report_id = r.id
                          AND media_type = 'image'
                          AND attachment_status = 'attached'
                        ORDER BY uploaded_at DESC
                        LIMIT 1
                    ) rm ON true
                    ORDER BY r.observed_at DESC
                    LIMIT 100
                    """
                )
            )
        ).mappings().all()

        villages = (
            await session.execute(
                text(
                    """
                    SELECT village_code, name, district, state,
                           ST_X(center_geom) AS lon, ST_Y(center_geom) AS lat
                    FROM villages
                    ORDER BY village_code
                    """
                )
            )
        ).mappings().all()

    return {
        "data": {
            "reports": [
                {
                    "id": r["id"],
                    "village_code": r["village_code"],
                    "village_name": r["village_name"],
                    "village_state": r["village_state"],
                    "issue_category": r["issue_category"],
                    "description": r["description"],
                    "landmark_text": r["landmark_text"],
                    "workflow_status": r["workflow_status"],
                    "ai_analysis_status": r["ai_analysis_status"],
                    "verification_status": r["verification_status"],
                    "observed_at": r["observed_at"].isoformat() if r["observed_at"] else None,
                    "lon": float(r["lon"]),
                    "lat": float(r["lat"]),
                    "photo_url": (
                        f"/live-media/{r['media_path'].rsplit('/', 1)[-1]}"
                        if r["media_path"] and r["media_bucket"] in ("local-live-media", "road-reports")
                        else None
                    ),
                }
                for r in rows
            ],
            "villages": [
                {
                    "village_code": v["village_code"],
                    "name": v["name"],
                    "district": v["district"],
                    "state": v["state"],
                    "lon": float(v["lon"]),
                    "lat": float(v["lat"]),
                }
                for v in villages
            ],
        },
        "meta": build_response_meta(request),
    }


@router.post(
    "/live-reports",
    operation_id="createLiveReport",
    summary="Persist a new citizen road report to Supabase",
)
async def create_live_report(request: Request) -> dict[str, Any]:
    """Insert a new citizen road report into Supabase PostgreSQL."""
    import uuid
    from datetime import datetime, timezone
    from sqlalchemy import text

    session_factory = getattr(request.app.state, "db_sessionmaker", None)
    if session_factory is None:
        raise ServiceUnavailableError(
            "Database session is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )

    payload = await request.json()
    village_code = str(payload.get("village_code") or "").strip()
    new_village_name = str(payload.get("new_village_name") or "").strip()
    new_village_state = str(payload.get("new_village_state") or "India").strip() or "India"
    issue_category = str(payload.get("issue_category") or "waterlogging").strip().lower()
    allowed_categories = {"normal", "potholes", "damaged", "muddy", "waterlogging", "obstruction", "unknown"}
    if issue_category not in allowed_categories:
        issue_category = "unknown"
    description = str(payload.get("description") or "").strip()
    landmark_text = str(payload.get("landmark_text") or "").strip() or None
    if len(description) < 3:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="Description must be at least 3 characters.")

    now = datetime.now(timezone.utc)
    report_id = uuid.uuid4()

    async with session_factory() as session:
        async with session.begin():
            vrow = None
            auto_created_village = False

            if new_village_name and payload.get("lon") is not None and payload.get("lat") is not None:
                vrow = (
                    await session.execute(
                        text(
                            "SELECT id, village_code, name, ST_X(center_geom) AS lon, ST_Y(center_geom) AS lat "
                            "FROM villages WHERE LOWER(name) = LOWER(:name) LIMIT 1"
                        ),
                        {"name": new_village_name},
                    )
                ).mappings().first()
                if vrow is None:
                    import json as _json
                    v_lon = float(payload["lon"])
                    v_lat = float(payload["lat"])
                    existing_count = int(
                        (await session.execute(text("SELECT COUNT(*) FROM villages"))).scalar() or 0
                    )
                    gen_code = f"V-{existing_count + 1:03d}"
                    # Ensure uniqueness in case of gaps
                    while (
                        await session.execute(
                            text("SELECT 1 FROM villages WHERE village_code = :c"),
                            {"c": gen_code},
                        )
                    ).first() is not None:
                        existing_count += 1
                        gen_code = f"V-{existing_count + 1:03d}"

                    new_vid = uuid.uuid4()
                    bbox = _json.dumps(
                        {
                            "min_lon": round(v_lon - 0.025, 4),
                            "min_lat": round(v_lat - 0.025, 4),
                            "max_lon": round(v_lon + 0.025, 4),
                            "max_lat": round(v_lat + 0.025, 4),
                        }
                    )
                    await session.execute(
                        text(
                            """
                            INSERT INTO villages (
                                id, village_code, name, district, state, country_code,
                                center_geom, bounding_box, provenance, is_synthetic,
                                dataset_version, disclaimer, reference_timestamp,
                                created_at, updated_at
                            ) VALUES (
                                :id, :code, :name, NULL, :state, 'IN',
                                ST_SetSRID(ST_MakePoint(:lon, :lat), 4326),
                                CAST(:bbox AS jsonb), 'observed', false,
                                'citizen-submitted-v1',
                                'Auto-registered from citizen report location (OpenStreetMap / GPS).',
                                :now, :now, :now
                            )
                            """
                        ),
                        {
                            "id": new_vid,
                            "code": gen_code,
                            "name": new_village_name[:160],
                            "state": new_village_state[:120],
                            "lon": v_lon,
                            "lat": v_lat,
                            "bbox": bbox,
                            "now": now,
                        },
                    )
                    vrow = {
                        "id": new_vid,
                        "village_code": gen_code,
                        "name": new_village_name[:160],
                        "lon": v_lon,
                        "lat": v_lat,
                    }
                    auto_created_village = True

            if vrow is None and village_code:
                vrow = (
                    await session.execute(
                        text("SELECT id, village_code, name, ST_X(center_geom) AS lon, ST_Y(center_geom) AS lat FROM villages WHERE village_code = :code"),
                        {"code": village_code},
                    )
                ).mappings().first()
            if vrow is None:
                vrow = (
                    await session.execute(
                        text("SELECT id, village_code, name, ST_X(center_geom) AS lon, ST_Y(center_geom) AS lat FROM villages ORDER BY village_code LIMIT 1")
                    )
                ).mappings().first()

            reporter_id = (
                await session.execute(text("SELECT id FROM profiles ORDER BY created_at ASC LIMIT 1"))
            ).scalar_one()

            lon = float(payload["lon"]) if payload.get("lon") is not None else float(vrow["lon"])
            lat = float(payload["lat"]) if payload.get("lat") is not None else float(vrow["lat"])
            village_code = str(vrow["village_code"])

            ai_vision = payload.get("ai_vision_result")
            ai_speech = payload.get("ai_speech_result")
            has_ai_result = isinstance(ai_vision, dict) or isinstance(ai_speech, dict)
            ai_status = "completed" if has_ai_result else "not_requested"

            await session.execute(
                text(
                    """
                    INSERT INTO reports (
                        id, reporter_id, village_id, gps_geom, issue_category,
                        description, landmark_text, observed_at,
                        workflow_status, ai_analysis_status, verification_status,
                        created_at, updated_at
                    ) VALUES (
                        :id, :rep, :vid, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326),
                        :cat, :desc, :landmark, :now,
                        'pending_verification', :ai_status, 'community_reported',
                        :now, :now
                    )
                    """
                ),
                {
                    "id": report_id,
                    "rep": reporter_id,
                    "vid": vrow["id"],
                    "lon": lon,
                    "lat": lat,
                    "cat": issue_category,
                    "desc": description,
                    "landmark": landmark_text,
                    "ai_status": ai_status,
                    "now": now,
                },
            )

            # Attach persisted road photograph to report_media so verifiers see it
            import json as _json_ai
            import re as _re
            from datetime import timedelta as _timedelta
            photo_filename = str(payload.get("photo_filename") or "").strip()
            photo_url: str | None = None
            attached_media_id: uuid.UUID | None = None
            if photo_filename and _re.fullmatch(r"[a-f0-9-]{36}\.(jpg|jpeg|png|webp)", photo_filename):
                photo_size = max(1, min(10485760, int(payload.get("photo_size_bytes") or 1)))
                photo_mime = str(payload.get("photo_mime") or "image/jpeg").strip()[:64]
                attached_media_id = uuid.uuid4()
                await session.execute(
                    text(
                        """
                        INSERT INTO report_media (
                            id, uploaded_by, village_id, report_id,
                            media_type, mime_type, storage_bucket, storage_object_path,
                            size_bytes, attachment_status, attached_at, expires_at, uploaded_at
                        ) VALUES (
                            :id, :rep, :vid, :rid,
                            'image', :mime, 'local-live-media', :path,
                            :size, 'attached', :now, :exp, :now
                        )
                        """
                    ),
                    {
                        "id": attached_media_id,
                        "rep": reporter_id,
                        "vid": vrow["id"],
                        "rid": report_id,
                        "mime": photo_mime,
                        "path": photo_filename,
                        "size": photo_size,
                        "now": now,
                        "exp": now + _timedelta(days=365),
                    },
                )
                photo_url = f"/live-media/{photo_filename}"

            # Persist structured AI Vision / Voice analysis records into ai_analyses
            if isinstance(ai_vision, dict):
                raw_conf = ai_vision.get("confidence")
                v_conf = float(raw_conf) if isinstance(raw_conf, (int, float)) and 0.0 <= float(raw_conf) <= 1.0 else None
                await session.execute(
                    text(
                        """
                        INSERT INTO ai_analyses (
                            id, report_id, media_id, analysis_type, status,
                            structured_payload, confidence, provenance,
                            requires_human_verification, model_provider, model_version,
                            completed_at, created_at
                        ) VALUES (
                            :id, :rid, :mid, 'vision', 'completed',
                            CAST(:payload AS jsonb), :conf, 'ai_inferred',
                            true, 'gemini', :mver, :now, :now
                        )
                        """
                    ),
                    {
                        "id": uuid.uuid4(),
                        "rid": report_id,
                        "mid": attached_media_id,
                        "payload": _json_ai.dumps(ai_vision),
                        "conf": v_conf,
                        "mver": str(ai_vision.get("model_name") or "gemini")[:64],
                        "now": now,
                    },
                )

            if isinstance(ai_speech, dict):
                raw_sconf = ai_speech.get("confidence")
                s_conf = float(raw_sconf) if isinstance(raw_sconf, (int, float)) and 0.0 <= float(raw_sconf) <= 1.0 else None
                await session.execute(
                    text(
                        """
                        INSERT INTO ai_analyses (
                            id, report_id, media_id, analysis_type, status,
                            structured_payload, confidence, provenance,
                            requires_human_verification, model_provider, model_version,
                            completed_at, created_at
                        ) VALUES (
                            :id, :rid, NULL, 'voice', 'completed',
                            CAST(:payload AS jsonb), :conf, 'ai_inferred',
                            true, 'gemini', 'gemini', :now, :now
                        )
                        """
                    ),
                    {
                        "id": uuid.uuid4(),
                        "rid": report_id,
                        "payload": _json_ai.dumps(ai_speech),
                        "conf": s_conf,
                        "now": now,
                    },
                )

    return {
        "data": {
            "id": str(report_id),
            "village_code": village_code,
            "village_name": vrow["name"],
            "auto_created_village": auto_created_village,
            "issue_category": issue_category,
            "description": description,
            "landmark_text": landmark_text,
            "workflow_status": "pending_verification",
            "ai_analysis_status": ai_status,
            "verification_status": "community_reported",
            "observed_at": now.isoformat(),
            "lon": lon,
            "lat": lat,
            "photo_url": photo_url,
        },
        "meta": build_response_meta(request),
    }


@router.post(
    "/live-reports/{report_id}/verify",
    operation_id="verifyLiveReport",
    summary="Approve, dispute, or reject a citizen road report (Administrator JWT required)",
)
async def verify_live_report(
    report_id: str,
    request: Request,
    _administrator: AuthenticatedUser = Depends(require_administrator),
) -> dict[str, Any]:
    """Update workflow_status & verification_status directly in Supabase.

    Enforces real Supabase Bearer JWT authentication and active administrator role.
    """
    import uuid
    from datetime import datetime, timezone
    from fastapi import HTTPException
    from sqlalchemy import text

    session_factory = getattr(request.app.state, "db_sessionmaker", None)
    if session_factory is None:
        raise ServiceUnavailableError(
            "Database session is not configured.",
            code=ErrorCode.DATABASE_UNAVAILABLE,
        )

    try:
        parsed_id = uuid.UUID(report_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid report UUID.") from exc

    payload = await request.json()
    decision = str(payload.get("decision") or "").strip().lower()
    if decision == "verify":
        wf, ver = "verified", "confirmed"
    elif decision == "dispute":
        wf, ver = "disputed", "disputed"
    elif decision == "reject":
        wf, ver = "rejected", "rejected"
    else:
        raise HTTPException(status_code=422, detail="decision must be verify, dispute, or reject.")

    now = datetime.now(timezone.utc)
    async with session_factory() as session:
        async with session.begin():
            res = await session.execute(
                text(
                    """
                    UPDATE reports
                    SET workflow_status = :wf, verification_status = :ver, updated_at = :now
                    WHERE id = :id
                    RETURNING id::text
                    """
                ),
                {"wf": wf, "ver": ver, "now": now, "id": parsed_id},
            )
            updated = res.scalar_one_or_none()
            if updated is None:
                raise HTTPException(status_code=404, detail="Report not found.")

    return {
        "data": {
            "id": updated,
            "workflow_status": wf,
            "verification_status": ver,
            "updated_at": now.isoformat(),
        },
        "meta": build_response_meta(request),
    }


@router.post(
    "/live-ai/analyze-image",
    operation_id="liveAnalyzeRoadImage",
    summary="Analyze an uploaded road photograph using Gemini Vision (Member 3)",
)
async def live_analyze_road_image(request: Request) -> dict[str, Any]:
    """Accept multipart image upload, run Member 3 RoadVisionAnalyzer, and return structured JSON."""
    import uuid
    from pathlib import Path
    from fastapi import HTTPException
    from starlette.datastructures import UploadFile

    from app.intelligence.schemas import ImageAnalysisRequest
    from app.intelligence.vision import RoadVisionAnalyzer

    form = await request.form()
    upload = form.get("file")
    if not isinstance(upload, UploadFile):
        raise HTTPException(status_code=422, detail="Please attach an image file under field 'file'.")

    filename = upload.filename or "road.jpg"
    suffix = Path(filename).suffix.lower() or ".jpg"
    if suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise HTTPException(status_code=422, detail="Unsupported image type. Use JPG, PNG, or WEBP.")

    data = await upload.read()
    if not data:
        raise HTTPException(status_code=422, detail="Uploaded image file is empty.")
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Uploaded image exceeds 10 MB limit.")

    saved_filename = f"{uuid.uuid4()}{suffix}"
    content_type = upload.content_type or f"image/{'jpeg' if suffix in ('.jpg', '.jpeg') else suffix.lstrip('.')}"

    # Write temporarily for Gemini Vision analyzer (also kept as local fallback)
    uploads_dir = (Path(__file__).resolve().parents[4] / "media" / "uploads").resolve()
    uploads_dir.mkdir(parents=True, exist_ok=True)
    saved_path = uploads_dir / saved_filename
    saved_path.write_bytes(data)

    # Persist permanently to Supabase Storage so photos survive Railway/container redeploys
    settings = getattr(request.app.state, "settings", None) or get_settings()
    if settings.is_storage_configured and settings.supabase_url and settings.supabase_secret_key:
        import httpx
        secret = settings.supabase_secret_key.get_secret_value().strip()
        up_headers = {"apikey": secret, "Content-Type": content_type, "x-upsert": "true"}
        if secret.startswith("eyJ") and secret.count(".") == 2:
            up_headers["Authorization"] = f"Bearer {secret}"
        bucket = settings.supabase_storage_bucket
        obj_url = f"{str(settings.supabase_url).rstrip('/')}/storage/v1/object/{bucket}/live-reports/{saved_filename}"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                await client.post(obj_url, content=data, headers=up_headers)
        except Exception:
            pass

    from app.core.config import get_settings
    from app.intelligence.schemas import ImageAnalysisRequest
    from app.intelligence.vision import RoadVisionAnalyzer
    from app.intelligence.vision.provider import GeminiVisionProvider

    settings = getattr(request.app.state, "settings", None) or get_settings()
    raw_gemini_key = getattr(settings, "gemini_api_key", None)
    gemini_api_key = (
        raw_gemini_key.get_secret_value()
        if hasattr(raw_gemini_key, "get_secret_value")
        else raw_gemini_key
    )
    provider = GeminiVisionProvider(
        api_key=gemini_api_key or None,
        model=getattr(settings, "gaonreach_vision_model", None) or None,
    )
    analyzer = RoadVisionAnalyzer(provider=provider)
    result = analyzer.analyze(
        ImageAnalysisRequest(
            report_id=f"live-{uuid.uuid4().hex[:8]}",
            image_path=str(saved_path),
        )
    )

    return {
        "data": {
            "status": result.status.value,
            "detected_conditions": [c.label.value for c in result.conditions],
            "severity": result.overall_severity.value,
            "confidence": result.confidence,
            "explanation": " ".join(result.reasons) if result.reasons else "",
            "warnings": result.warnings,
            "uncertainty_level": result.uncertainty.level.value if result.uncertainty else "high",
            "model_name": result.model_name,
            "errors": [e.message for e in result.errors],
            "photo_filename": saved_filename,
            "photo_url": f"/live-media/{saved_filename}",
            "photo_mime": upload.content_type or f"image/{suffix.lstrip('.')}",
            "photo_size_bytes": len(data),
        },
        "meta": build_response_meta(request),
    }


@router.post(
    "/live-ai/transcribe-audio",
    operation_id="liveTranscribeRoadAudio",
    summary="Transcribe and extract a citizen voice report using Gemini Speech (Member 3)",
)
async def live_transcribe_road_audio(request: Request) -> dict[str, Any]:
    """Accept multipart audio upload, transcribe with Gemini Speech, and extract structured report fields."""
    import os
    import tempfile
    import uuid
    from pathlib import Path
    from fastapi import HTTPException
    from starlette.datastructures import UploadFile

    from app.core.config import get_settings
    from app.intelligence.extraction import extract_from_transcription
    from app.intelligence.schemas import SpeechTranscriptionRequest
    from app.intelligence.speech import RoadSpeechTranscriber
    from app.intelligence.speech.provider import GeminiSpeechProvider

    form = await request.form()
    upload = form.get("file")
    if not isinstance(upload, UploadFile):
        raise HTTPException(status_code=422, detail="Please attach an audio file under field 'file'.")

    filename = upload.filename or "report.wav"
    suffix = Path(filename).suffix.lower() or ".wav"
    if suffix not in {".wav", ".mp3", ".m4a", ".ogg", ".webm", ".flac"}:
        raise HTTPException(status_code=422, detail="Unsupported audio type. Use WAV, MP3, M4A, OGG, or WEBM.")

    data = await upload.read()
    if not data:
        raise HTTPException(status_code=422, detail="Uploaded audio file is empty.")

    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(data)
            tmp_path = tmp.name

        settings = getattr(request.app.state, "settings", None) or get_settings()
        raw_gemini_key = getattr(settings, "gemini_api_key", None)
        gemini_api_key = (
            raw_gemini_key.get_secret_value()
            if hasattr(raw_gemini_key, "get_secret_value")
            else raw_gemini_key
        )
        speech_provider = GeminiSpeechProvider(
            api_key=gemini_api_key or None,
            model=getattr(settings, "gaonreach_speech_model", None) or None,
        )
        transcriber = RoadSpeechTranscriber(provider=speech_provider)
        tr = transcriber.transcribe(
            SpeechTranscriptionRequest(
                report_id=f"live-{uuid.uuid4().hex[:8]}",
                audio_path=tmp_path,
            )
        )
        ext = extract_from_transcription(tr)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    return {
        "data": {
            "status": tr.status.value,
            "transcript": tr.transcript,
            "language": tr.detected_language.value if tr.detected_language else "unknown",
            "confidence": tr.confidence,
            "extracted_conditions": [c.value for c in ext.condition_labels],
            "landmark": ext.landmarks[0] if ext.landmarks else None,
            "severity": ext.severity.value if ext.severity else "unknown",
            "warnings": tr.warnings + ext.warnings,
            "errors": [e.message for e in tr.errors],
        },
        "meta": build_response_meta(request),
    }
