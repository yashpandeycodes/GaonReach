"""Developer-operated live authentication verification script (Phase 3).

Safety Rules:
- Requires explicit `--execute` flag; refuses automatic execution without opt-in.
- Prompts interactively for email and uses `getpass` for password (no secret CLI flags).
- Never prints access tokens, refresh tokens, passwords, or keys, and never writes token files.
- Never auto-creates accounts or promotes privileged roles.
- Note: The first authenticated `GET /api/v1/users/me` call for a verified Supabase account
  automatically provisions a default `citizen` profile in PostgreSQL (`profiles.id == auth.users.id`).
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import load_settings  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Safely verify live GaonReach Supabase authentication against local FastAPI."
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Explicit opt-in required to contact Supabase Auth and local backend.",
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000",
        help="Target FastAPI backend base URL (default: http://127.0.0.1:8000).",
    )
    args = parser.parse_args(argv)

    if not args.execute:
        print(
            "Dry notice: pass `--execute` explicitly to run interactive live auth checks.\n"
            "Note: First authenticated GET /api/v1/users/me provisions a default 'citizen' profile."
        )
        return 0

    settings = load_settings()
    if not settings.is_auth_configured or settings.supabase_url is None or settings.supabase_publishable_key is None:
        print("ERROR: SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY must be set in backend/.env.")
        return 1

    email = input("Confirmed test account email: ").strip()
    if not email or "@" not in email:
        print("ERROR: Valid email address is required.")
        return 1
    password = getpass.getpass("Account password (hidden): ")
    if not password:
        print("ERROR: Empty password rejected.")
        return 1

    supabase_base = str(settings.supabase_url).rstrip("/")
    pub_key = settings.supabase_publishable_key.get_secret_value()
    backend_base = args.base_url.rstrip("/")
    access_token: str | None = None

    try:
        with httpx.Client(timeout=float(settings.auth_request_timeout), verify=True, follow_redirects=False) as client:
            # 1. Authenticate user with Supabase Auth password grant in memory only
            auth_resp = client.post(
                f"{supabase_base}/auth/v1/token?grant_type=password",
                headers={"apikey": pub_key, "Content-Type": "application/json"},
                json={"email": email, "password": password},
            )
            password = ""
            if auth_resp.status_code != 200:
                print(f"Supabase Auth login failed cleanly (HTTP {auth_resp.status_code}).")
                return 1
            auth_json = auth_resp.json()
            access_token = auth_json.get("access_token")
            if not isinstance(access_token, str) or not access_token:
                print("ERROR: Supabase login response did not contain an access token.")
                return 1

            # 2. Check /api/v1/health
            h_resp = client.get(f"{backend_base}/api/v1/health")
            print(f"GET /api/v1/health -> HTTP {h_resp.status_code}")
            if h_resp.status_code != 200:
                return 1

            # 3. Check unauthenticated /api/v1/users/me -> 401
            unauth_resp = client.get(f"{backend_base}/api/v1/users/me")
            print(f"GET /api/v1/users/me (unauthenticated) -> HTTP {unauth_resp.status_code}")
            if unauth_resp.status_code != 401:
                return 1

            # 4. Check invalid Bearer token -> 401
            bad_resp = client.get(
                f"{backend_base}/api/v1/users/me",
                headers={"Authorization": "Bearer invalid.jwt.token"},
            )
            print(f"GET /api/v1/users/me (invalid token) -> HTTP {bad_resp.status_code}")
            if bad_resp.status_code != 401:
                return 1

            # 5. First authenticated /api/v1/users/me (provisions citizen profile if missing)
            me1 = client.get(
                f"{backend_base}/api/v1/users/me",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            print(f"GET /api/v1/users/me (1st call) -> HTTP {me1.status_code}")
            if me1.status_code != 200:
                return 1
            d1 = me1.json()["data"]
            print(
                f"Resolved identity: user_id={d1['user_id']} role={d1['role']} "
                f"status={d1['status']} village_id={d1['village_id']}"
            )

            # 6. Repeat authenticated /api/v1/users/me (verifies idempotency)
            me2 = client.get(
                f"{backend_base}/api/v1/users/me",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            print(f"GET /api/v1/users/me (2nd call) -> HTTP {me2.status_code}")
            if me2.status_code != 200 or me2.json()["data"]["user_id"] != d1["user_id"]:
                print("ERROR: Idempotency check failed on repeat /users/me request.")
                return 1

        print("Manual live auth verification PASSED (zero tokens printed or persisted).")
        return 0
    finally:
        password = ""
        access_token = None


if __name__ == "__main__":
    raise SystemExit(main())
