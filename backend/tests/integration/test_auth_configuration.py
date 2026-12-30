"""Offline tests for Supabase Auth configuration validation and secret protection."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_valid_supabase_origins_and_auth_configured_flag() -> None:
    s_unconfigured = Settings(_env_file=None)
    assert s_unconfigured.is_auth_configured is False

    s_partial = Settings(_env_file=None, SUPABASE_URL="https://demo-proj.supabase.co")
    assert s_partial.is_auth_configured is False

    s_ready_co = Settings(
        _env_file=None,
        SUPABASE_URL="https://demo-proj.supabase.co",
        SUPABASE_PUBLISHABLE_KEY="sb_publishable_demo_key",
    )
    assert s_ready_co.is_auth_configured is True
    assert s_ready_co.auth_request_timeout == 5.0
    assert s_ready_co.auth_require_confirmed_email is True
    assert s_ready_co.auth_max_token_length == 8192

    s_ready_com = Settings(
        _env_file=None,
        SUPABASE_URL="https://demo-proj.supabase.com",
        SUPABASE_PUBLISHABLE_KEY="sb_publishable_demo_key",
    )
    assert s_ready_com.is_auth_configured is True


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://demo-proj.supabase.co",
        "https://evil.example.com",
        "https://supabase.co",
        "https://demo-proj.supabase.co/auth/v1",
        "https://demo-proj.supabase.co?next=https://evil.com",
        "https://user:pass@demo-proj.supabase.co",
        "https://127.0.0.1:8000",
    ],
)
def test_invalid_supabase_urls_rejected(bad_url: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None, SUPABASE_URL=bad_url)
    assert "pass@" not in str(exc_info.value)


def test_auth_timeout_bounds_and_secret_masking() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, AUTH_REQUEST_TIMEOUT=0.1)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, AUTH_REQUEST_TIMEOUT=60.0)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, AUTH_MAX_TOKEN_LENGTH=64)

    pub_secret = "sb_pub_super_secret_123"
    srv_secret = "sb_srv_super_secret_456"
    s = Settings(
        _env_file=None,
        SUPABASE_URL="https://demo-proj.supabase.co",
        SUPABASE_PUBLISHABLE_KEY=pub_secret,
        SUPABASE_SECRET_KEY=srv_secret,
    )
    rendered = repr(s)
    assert pub_secret not in rendered
    assert srv_secret not in rendered
