"""Offline tests for ProfileRepository SQL/concurrency logic and AuthService provisioning."""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, ServiceUnavailableError
from app.integrations.supabase_auth import SupabaseAuthClient, VerifiedSupabaseIdentity
from app.models.enums import ProfileStatus, UserRole
from app.models.profile import Profile
from app.repositories.profile import ProfileRecord, ProfileRepository
from app.services.auth import AuthService, DEFAULT_DISPLAY_NAME, normalize_display_name


def _identity(
    uid: uuid.UUID,
    *,
    display_name: str | None = "Ramesh Nayak",
    lang: str | None = "or",
) -> VerifiedSupabaseIdentity:
    return VerifiedSupabaseIdentity(
        user_id=uid,
        email="ramesh@example.org",
        email_confirmed=True,
        is_anonymous=False,
        display_name_candidate=display_name,
        preferred_language_hint=lang,
    )


def _profile_record(
    uid: uuid.UUID,
    *,
    role: str = "citizen",
    status: str = "active",
    display_name: str = "Ramesh Nayak",
    village_code: str | None = None,
) -> ProfileRecord:
    now = datetime(2026, 12, 30, 5, 0, tzinfo=timezone.utc)
    return ProfileRecord(
        id=uid,
        display_name=display_name,
        role=role,
        status=status,
        village_id=uuid.uuid4() if village_code else None,
        village_code=village_code,
        preferred_language="or",
        created_at=now,
        updated_at=now,
    )


def test_normalize_display_name_sanitizes_unsafe_inputs_and_never_uses_email() -> None:
    assert normalize_display_name(None) == DEFAULT_DISPLAY_NAME
    assert normalize_display_name("   \r\n\t\x00  ") == DEFAULT_DISPLAY_NAME
    assert normalize_display_name("citizen@example.org") == DEFAULT_DISPLAY_NAME
    assert normalize_display_name("  Asha\x00\n  Devi\t ") == "Asha Devi"
    overlong = "A" * 160
    cleaned = normalize_display_name(overlong)
    assert len(cleaned) == 120


def test_profile_repository_uses_parameterized_on_conflict_do_nothing_and_commits() -> None:
    uid = uuid.UUID("2c8d8b74-3a91-4d49-8c3e-6b4e92b5f101")
    now = datetime(2026, 12, 30, 5, 0, tzinfo=timezone.utc)
    orm_profile = Profile(
        id=uid,
        display_name="Citizen User",
        role="citizen",
        status="active",
        village_id=None,
        preferred_language="hi",
        created_at=now,
        updated_at=now,
    )

    executed_sql: list[str] = []
    call_idx = 0

    async def _exec(stmt, *_a, **_k):
        nonlocal call_idx
        call_idx += 1
        sql_s = str(stmt.compile(dialect=postgresql.dialect()))
        executed_sql.append(sql_s)
        res = MagicMock()
        if call_idx == 1:
            # First SELECT (by id) -> missing -> trigger INSERT
            res.scalar_one_or_none.return_value = uid
        else:
            res.first.return_value = (orm_profile, None)
        return res

    session = MagicMock(spec=AsyncSession)
    session.execute = AsyncMock(side_effect=_exec)
    session.commit = AsyncMock()
    session.rollback = AsyncMock()

    repo = ProfileRepository()
    record, created = asyncio.run(
        repo.provision_citizen_if_missing(
            session,
            user_id=uid,
            display_name="Citizen User",
            preferred_language="hi",
        )
    )
    assert created is True
    assert record.id == uid
    assert record.role == "citizen"
    assert record.status == "active"
    session.commit.assert_awaited_once()
    session.rollback.assert_not_awaited()
    assert "ON CONFLICT (id) DO NOTHING" in executed_sql[0]
    assert "LEFT OUTER JOIN villages" in executed_sql[1]


def test_concurrent_first_login_conflict_rolls_back_and_recovers_authoritative_profile() -> None:
    uid = uuid.UUID("2c8d8b74-3a91-4d49-8c3e-6b4e92b5f202")
    now = datetime(2026, 12, 30, 5, 0, tzinfo=timezone.utc)
    existing_admin = Profile(
        id=uid,
        display_name="Block Officer",
        role="administrator",
        status="active",
        village_id=uuid.uuid4(),
        preferred_language="en",
        created_at=now,
        updated_at=now,
    )

    call_idx = 0

    async def _exec(_stmt, *_a, **_k):
        nonlocal call_idx
        call_idx += 1
        res = MagicMock()
        if call_idx == 1:
            # INSERT ... ON CONFLICT DO NOTHING RETURNING id returns None on race
            res.scalar_one_or_none.return_value = None
        else:
            res.first.return_value = (existing_admin, "V-001")
        return res

    session = MagicMock(spec=AsyncSession)
    session.execute = AsyncMock(side_effect=_exec)
    session.commit = AsyncMock()
    session.rollback = AsyncMock()

    repo = ProfileRepository()
    record, created = asyncio.run(
        repo.provision_citizen_if_missing(session, user_id=uid, display_name="Ignored Name")
    )
    assert created is False
    assert record.role == "administrator"
    assert record.village_code == "V-001"
    assert record.display_name == "Block Officer"
    session.rollback.assert_awaited_once()
    session.commit.assert_not_awaited()


def test_repository_aborts_on_unrelated_integrity_error_or_missing_race_row() -> None:
    uid = uuid.uuid4()
    session = MagicMock(spec=AsyncSession)
    session.execute = AsyncMock(
        side_effect=IntegrityError("INSERT", {}, Exception("fk_profiles_id_auth_users violated"))
    )
    session.rollback = AsyncMock()
    repo = ProfileRepository()

    with pytest.raises(ServiceUnavailableError):
        asyncio.run(repo.provision_citizen_if_missing(session, user_id=uid, display_name="User"))
    session.rollback.assert_awaited_once()

    # Missing row even after conflict recovery raises 503 instead of failing silently
    res_none = MagicMock()
    res_none.scalar_one_or_none.return_value = None
    res_none.first.return_value = None
    session2 = MagicMock(spec=AsyncSession)
    session2.execute = AsyncMock(return_value=res_none)
    session2.rollback = AsyncMock()
    with pytest.raises(ServiceUnavailableError):
        asyncio.run(repo.provision_citizen_if_missing(session2, user_id=uid, display_name="User"))
    session2.rollback.assert_awaited_once()

    # Database operational failure on lookup raises sanitized 503
    session3 = MagicMock(spec=AsyncSession)
    session3.execute = AsyncMock(side_effect=OperationalError("SELECT", {}, Exception("db down")))
    with pytest.raises(ServiceUnavailableError):
        asyncio.run(repo.get_by_id_with_village(session3, uid))


def test_auth_service_preserves_existing_roles_denies_suspended_and_orders_verification_before_db() -> None:
    uid = uuid.UUID("2c8d8b74-3a91-4d49-8c3e-6b4e92b5f303")
    events: list[str] = []

    class _FakeAuthClient:
        async def verify_access_token(self, _tok: str) -> VerifiedSupabaseIdentity:
            events.append("verify_http")
            return _identity(uid, display_name="Suspicious Admin <script>\x00")

    class _FakeRepo:
        def __init__(self, record: ProfileRecord | None) -> None:
            self._rec = record
            self.provision_called = False

        async def get_by_id_with_village(self, _s: AsyncSession, _id: uuid.UUID) -> ProfileRecord | None:
            events.append("db_lookup")
            return self._rec

        async def provision_citizen_if_missing(
            self, _s: AsyncSession, *, user_id: uuid.UUID, display_name: str, preferred_language: str | None = None
        ) -> tuple[ProfileRecord, bool]:
            events.append("db_provision")
            self.provision_called = True
            return _profile_record(user_id, role="citizen", status="active", display_name=display_name), True

    fake_session = MagicMock(spec=AsyncSession)

    # 1. Verify remote HTTP runs BEFORE DB operations on new user -> citizen profile
    repo_new = _FakeRepo(None)
    svc_new = AuthService(_FakeAuthClient(), repo_new)  # type: ignore[arg-type]
    user = asyncio.run(svc_new.authenticate_token("tok", session=fake_session))
    assert events == ["verify_http", "db_lookup", "db_provision"]
    assert user.role == UserRole.CITIZEN
    assert user.status == ProfileStatus.ACTIVE
    assert "\x00" not in user.display_name

    # 2. Existing responder & admin preserved cleanly without overwrite
    for expected_role in ("citizen", "emergency_responder", "administrator"):
        repo_existing = _FakeRepo(_profile_record(uid, role=expected_role, village_code="V-001"))
        svc_existing = AuthService(_FakeAuthClient(), repo_existing)  # type: ignore[arg-type]
        resolved = asyncio.run(svc_existing.authenticate_token("tok", session=fake_session))
        assert repo_existing.provision_called is False
        assert resolved.role == UserRole(expected_role)
        assert resolved.village_code == "V-001"

    # 3. Suspended account (even suspended admin) preserved and rejected with 403
    repo_susp = _FakeRepo(_profile_record(uid, role="administrator", status="suspended"))
    svc_susp = AuthService(_FakeAuthClient(), repo_susp)  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError, match="suspended"):
        asyncio.run(svc_susp.authenticate_token("tok", session=fake_session))
    assert repo_susp.provision_called is False

    # 4. Unknown role or status in DB fails closed (403)
    repo_bad_role = _FakeRepo(_profile_record(uid, role="super_hacker", status="active"))
    with pytest.raises(ForbiddenError):
        asyncio.run(AuthService(_FakeAuthClient(), repo_bad_role).authenticate_token("tok", session=fake_session))  # type: ignore[arg-type]
