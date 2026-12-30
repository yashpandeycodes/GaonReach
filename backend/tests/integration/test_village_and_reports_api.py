"""Focused offline regression tests for Phase 4 GIS APIs & Phase 5 reporting/media flows."""

from __future__ import annotations

import asyncio
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from io import BytesIO
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import UploadFile
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import AppError, ConflictError, ForbiddenError
from app.integrations.supabase_auth import SupabaseAuthClient, VerifiedSupabaseIdentity
from app.integrations.supabase_storage import SupabaseStorageClient
from app.main import create_app
from app.models.enums import MediaAttachmentStatus, MediaKind
from app.models.report_media import ReportMedia
from app.repositories.profile import ProfileRecord
from app.repositories.report import MediaDBRecord, ReportDBRecord, ReportRepository
from app.repositories.village import VillageIdentity
from app.schemas.reports import ReportCreateRequest
from app.schemas.villages import GeoJSONPoint
from app.services.auth import AuthenticatedUser
from app.services.media import MediaService, detect_media_mime


def _make_auth_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        SUPABASE_URL="https://demo-proj.supabase.co",
        SUPABASE_PUBLISHABLE_KEY="sb_pub_test_001",
        SUPABASE_SECRET_KEY="sb_secret_test_001",
        SUPABASE_STORAGE_BUCKET="road-reports",
    )


def test_geometry_validation_rejects_out_of_range_and_non_finite_coords() -> None:
    with pytest.raises(ValidationError):
        GeoJSONPoint(coordinates=[181.0, 20.0])
    with pytest.raises(ValidationError):
        GeoJSONPoint(coordinates=[85.8, -95.0])
    with pytest.raises(ValidationError):
        GeoJSONPoint(coordinates=[float("nan"), 20.0])


def test_residential_access_requires_responder_or_admin_and_no_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    uid_cit = uuid.UUID("11111111-1111-4111-8111-111111111111")
    uid_resp = uuid.UUID("22222222-2222-4222-8222-222222222222")
    now = datetime(2026, 12, 30, 5, 0, tzinfo=timezone.utc)

    tokens = {
        "tok_cit": VerifiedSupabaseIdentity(uid_cit, "cit@example.org", True, False, "Citizen"),
        "tok_resp": VerifiedSupabaseIdentity(uid_resp, "resp@example.org", True, False, "Responder"),
    }
    profiles = {
        uid_cit: ProfileRecord(uid_cit, "Citizen", "citizen", "active", None, None, None, now, now),
        uid_resp: ProfileRecord(
            uid_resp, "Responder", "emergency_responder", "active", None, None, None, now, now
        ),
    }

    def _auth_handler(req: httpx.Request) -> httpx.Response:
        tok = req.headers.get("authorization", "").replace("Bearer ", "")
        ident = tokens.get(tok)
        if not ident:
            return httpx.Response(401, json={"msg": "invalid"})
        return httpx.Response(
            200,
            json={
                "id": str(ident.user_id),
                "email": ident.email,
                "email_confirmed_at": "2026-12-30T04:00:00Z",
                "is_anonymous": False,
            },
        )

    @asynccontextmanager
    async def _fake_scope(_f):
        yield MagicMock()

    settings = _make_auth_settings()
    app = create_app(settings=settings)
    monkeypatch.setattr(
        "app.repositories.profile.ProfileRepository.get_by_id_with_village",
        AsyncMock(side_effect=lambda _s, uid: profiles.get(uid)),
    )
    monkeypatch.setattr("app.database.session.session_scope", _fake_scope)
    monkeypatch.setattr(
        "app.services.village.VillageService.list_residential_access",
        AsyncMock(
            return_value={
                "village_id": "V-001",
                "residential_access": {"type": "FeatureCollection", "features": []},
            }
        ),
    )

    with TestClient(app, raise_server_exceptions=False) as tc:
        app.state.supabase_auth_client = SupabaseAuthClient(
            settings, transport=httpx.MockTransport(_auth_handler)
        )
        app.state.db_sessionmaker = MagicMock()

        assert tc.get("/api/v1/villages/V-001/residential-access").status_code == 401
        assert (
            tc.get(
                "/api/v1/villages/V-001/residential-access",
                headers={"Authorization": "Bearer tok_cit"},
            ).status_code
            == 403
        )
        r_ok = tc.get(
            "/api/v1/villages/V-001/residential-access",
            headers={"Authorization": "Bearer tok_resp"},
        )
        assert r_ok.status_code == 200
        assert r_ok.headers.get("cache-control") == "no-store"


def test_media_upload_magic_bytes_size_limit_and_compensating_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    jpeg_bytes = b"\xff\xd8\xff\xe0" + b"\x00" * 32
    assert detect_media_mime(png_bytes) == "image/png"
    assert detect_media_mime(jpeg_bytes) == "image/jpeg"

    settings = _make_auth_settings()
    deleted_paths: list[str] = []

    def _storage_handler(req: httpx.Request) -> httpx.Response:
        if req.method == "POST" and "/object/sign/" not in str(req.url):
            # Confirm sb_secret_* is sent via apikey, NOT Authorization: Bearer
            assert req.headers.get("apikey") == "sb_secret_test_001"
            assert "authorization" not in {k.lower() for k in req.headers}
            assert req.headers.get("x-upsert") == "false"
            return httpx.Response(200, json={"Key": "road-reports/temp/ok.png"})
        if req.method == "DELETE":
            deleted_paths.append(req.content.decode("utf-8"))
            return httpx.Response(200, json=[])
        return httpx.Response(200, json={"signedURL": "/object/sign/road-reports/temp/ok.png?token=abc"})

    storage_client = SupabaseStorageClient(
        settings, transport=httpx.MockTransport(_storage_handler)
    )
    user = AuthenticatedUser(
        user_id=uuid.UUID("2c8d8b74-3a91-4d49-8c3e-6b4e92b5f101"),
        email="cit@example.org",
        display_name="Citizen",
        role="citizen",  # type: ignore[arg-type]
        status="active",  # type: ignore[arg-type]
        village_id=None,
        village_code=None,
        preferred_language="or",
        created_at=datetime(2026, 12, 30, 5, 0, tzinfo=timezone.utc),
    )

    fake_village_svc = MagicMock()
    fake_village_svc.get_village_identity_or_404 = AsyncMock(
        return_value=VillageIdentity(
            id=uuid.uuid4(),
            village_code="V-001",
            is_synthetic=True,
            provenance="synthetic",
            reference_timestamp=None,
        )
    )
    fake_repo = MagicMock()
    fake_repo.create_media_record = AsyncMock(side_effect=RuntimeError("db write crash"))
    fake_repo.media_record_exists = AsyncMock(return_value=False)

    @asynccontextmanager
    async def _fake_scope(_f):
        yield MagicMock()

    monkeypatch.setattr("app.services.media.session_scope", _fake_scope)

    svc = MediaService(
        settings=settings,
        storage_client=storage_client,
        village_service=fake_village_svc,
        report_repo=fake_repo,
    )

    # 1. Mismatched magic bytes (PNG bytes declared as image/jpeg) -> 415
    bad_upload = UploadFile(
        file=BytesIO(png_bytes),
        filename="photo.jpg",
        headers={"content-type": "image/jpeg"},
    )
    with pytest.raises(AppError) as exc_415:
        asyncio.run(
            svc.upload_temporary_media(
                user=user,
                village_code="V-001",
                media_type=MediaKind.IMAGE,
                upload=bad_upload,
                session_factory=MagicMock(),
            )
        )
    assert exc_415.value.status_code == 415

    # 2. Oversized file (> 10 MiB) -> 413
    big_upload = UploadFile(
        file=BytesIO(png_bytes + b"\x00" * 10_485_800),
        filename="huge.png",
        headers={"content-type": "image/png"},
    )
    with pytest.raises(AppError) as exc_413:
        asyncio.run(
            svc.upload_temporary_media(
                user=user,
                village_code="V-001",
                media_type=MediaKind.IMAGE,
                upload=big_upload,
                session_factory=MagicMock(),
            )
        )
    assert exc_413.value.status_code == 413

    # 3. DB persistence failure triggers compensating deletion of uploaded object
    good_upload = UploadFile(
        file=BytesIO(png_bytes),
        filename="../evil\\name.png",
        headers={"content-type": "image/png"},
    )
    with pytest.raises(RuntimeError, match="db write crash"):
        asyncio.run(
            svc.upload_temporary_media(
                user=user,
                village_code="V-001",
                media_type=MediaKind.IMAGE,
                upload=good_upload,
                session_factory=MagicMock(),
            )
        )
    assert len(deleted_paths) == 1
    assert ".." not in deleted_paths[0]


def test_atomic_media_attachment_ownership_expiry_and_duplicate_checks() -> None:
    owner_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
    other_id = uuid.UUID("22222222-2222-4222-8222-222222222222")
    village_id = uuid.UUID("33333333-3333-4333-8333-333333333333")
    media_id = uuid.UUID("44444444-4444-4444-8444-444444444444")
    now = datetime(2026, 12, 30, 10, 0, tzinfo=timezone.utc)

    # Reject same UUID in both photo_media_id and voice_media_id
    with pytest.raises(ValidationError):
        ReportCreateRequest(
            village_id="V-001",
            location=GeoJSONPoint(coordinates=[85.8255, 20.2913]),
            issue_category="waterlogging",  # type: ignore[arg-type]
            description="Waterlogging on main road segment",
            observed_at=now,
            photo_media_id=media_id,
            voice_media_id=media_id,
        )

    repo = ReportRepository()

    def _mock_session_with_media(media_row: ReportMedia) -> MagicMock:
        res = MagicMock()
        res.scalars.return_value.all.return_value = [media_row]
        sess = MagicMock(spec=AsyncSession)
        sess.execute = AsyncMock(return_value=res)
        sess.flush = AsyncMock()
        sess.commit = AsyncMock()
        sess.rollback = AsyncMock()
        return sess

    # 1. Foreign media ownership -> 403 Forbidden + rollback
    foreign_media = ReportMedia(
        id=media_id,
        uploaded_by=other_id,
        village_id=village_id,
        report_id=None,
        media_type="image",
        mime_type="image/jpeg",
        storage_bucket="road-reports",
        storage_object_path="temp/V-001/other/m.jpg",
        size_bytes=1024,
        attachment_status=MediaAttachmentStatus.UNATTACHED.value,
        uploaded_at=now,
        expires_at=now + timedelta(hours=1),
    )
    sess_foreign = _mock_session_with_media(foreign_media)
    with pytest.raises(ForbiddenError):
        asyncio.run(
            repo.create_report_with_media(
                sess_foreign,
                reporter_id=owner_id,
                village_id=village_id,
                segment_id=None,
                landmark_id=None,
                lon=85.8255,
                lat=20.2913,
                issue_category="waterlogging",
                description="Test road issue description",
                landmark_text=None,
                observed_at=now,
                now_utc=now,
                media_slots=[(MediaKind.IMAGE, media_id)],
            )
        )
    sess_foreign.rollback.assert_awaited_once()
    sess_foreign.commit.assert_not_awaited()

    # 2. Expired media -> 409 Conflict + rollback
    expired_media = ReportMedia(
        id=media_id,
        uploaded_by=owner_id,
        village_id=village_id,
        report_id=None,
        media_type="image",
        mime_type="image/jpeg",
        storage_bucket="road-reports",
        storage_object_path="temp/V-001/owner/m.jpg",
        size_bytes=1024,
        attachment_status=MediaAttachmentStatus.UNATTACHED.value,
        uploaded_at=now - timedelta(hours=2),
        expires_at=now - timedelta(minutes=1),
    )
    sess_exp = _mock_session_with_media(expired_media)
    with pytest.raises(ConflictError, match="expired"):
        asyncio.run(
            repo.create_report_with_media(
                sess_exp,
                reporter_id=owner_id,
                village_id=village_id,
                segment_id=None,
                landmark_id=None,
                lon=85.8255,
                lat=20.2913,
                issue_category="waterlogging",
                description="Test road issue description",
                landmark_text=None,
                observed_at=now,
                now_utc=now,
                media_slots=[(MediaKind.IMAGE, media_id)],
            )
        )
    sess_exp.rollback.assert_awaited_once()


def test_report_detail_idor_protection_prevents_other_citizen_access() -> None:
    from app.services.report import ReportService

    owner_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
    other_citizen_id = uuid.UUID("99999999-9999-4999-8999-999999999999")
    report_id = uuid.UUID("77777777-7777-4777-8777-777777777777")
    now = datetime(2026, 12, 30, 10, 0, tzinfo=timezone.utc)

    db_report = ReportDBRecord(
        id=report_id,
        reporter_id=owner_id,
        village_id=uuid.uuid4(),
        village_code="V-001",
        segment_code="R-027",
        landmark_code=None,
        location_geojson={"type": "Point", "coordinates": [85.8255, 20.2913]},
        issue_category="waterlogging",
        description="Private citizen report description",
        landmark_text=None,
        observed_at=now,
        created_at=now,
        updated_at=now,
        workflow_status="submitted",
        ai_analysis_status="not_requested",
        verification_status="community_reported",
        media_items=(),
        latest_ai=None,
    )
    fake_repo = MagicMock()
    fake_repo.get_report_by_id = AsyncMock(return_value=db_report)
    svc = ReportService(settings=_make_auth_settings(), report_repo=fake_repo)

    other_user = AuthenticatedUser(
        user_id=other_citizen_id,
        email="other@example.org",
        display_name="Other",
        role="citizen",  # type: ignore[arg-type]
        status="active",  # type: ignore[arg-type]
        village_id=None,
        village_code=None,
        preferred_language=None,
        created_at=now,
    )
    with pytest.raises(ForbiddenError):
        asyncio.run(svc.get_report(MagicMock(), user=other_user, report_id=report_id))
