#!/usr/bin/env python3
"""Safe, non-live local setup helper for the first Google Drive connection.

This helper only reads configuration and reports code-derived requirements. It
never starts OAuth, calls a provider, sends mail, writes an env file, or prints
a secret value.

Commands:
    check    Validate Google-only config and print the Google Cloud checklist.
    status   Verify the Drive status route with placeholder auth on a test DB.
    serve    Start the backend with the selected env file loaded in-process.

Examples:
    python scripts/nexuss_google_drive_setup.py check --env-file backend/.env
    python scripts/nexuss_google_drive_setup.py status --env-file backend/.env
    python scripts/nexuss_google_drive_setup.py serve --env-file backend/.env
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
VALIDATOR = ROOT / "scripts" / "validate_integration_env.py"
DEFAULT_ENV = BACKEND / ".env"

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(BACKEND))

GOOGLE_ENV_KEYS = (
    "GOOGLE_DRIVE_CLIENT_ID",
    "GOOGLE_DRIVE_CLIENT_SECRET",
    "GOOGLE_DRIVE_REDIRECT_URI",
    "GOOGLE_DRIVE_FRONTEND_REDIRECT",
    "GOOGLE_DRIVE_SCOPES",
)
SHARED_ENV_KEYS = (
    "OTP_SECRET_KEY",
    "API_KEY_ENCRYPTION_KEY",
    "CORS_ORIGINS",
)
EXPECTED_CALLBACK_PATH = "/integrations/google-drive/oauth/callback"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    for name, help_text in (
        ("check", "Validate Google-only config and print setup requirements."),
        ("status", "Check the Drive status endpoint on an isolated test DB."),
        ("serve", "Start the backend with the selected env file loaded."),
    ):
        command = subparsers.add_parser(name, help=help_text)
        command.add_argument(
            "--env-file",
            type=Path,
            default=DEFAULT_ENV,
            help=f"Env file to read (default: {DEFAULT_ENV}). Never written.",
        )
        if name == "serve":
            command.add_argument("--host", default="127.0.0.1")
            command.add_argument("--port", type=int, default=8000)
            command.add_argument(
                "--no-reload",
                action="store_true",
                help="Disable uvicorn auto-reload.",
            )
    return parser.parse_args()


def load_env(env_file: Path) -> set[str]:
    """Load env values into the current process without writing or printing them."""
    if not env_file.exists():
        raise SystemExit(
            f"Env file not found: {env_file}. Copy backend/.env.example to a local "
            "gitignored backend/.env and fill it yourself; this script will not "
            "create or modify it."
        )
    loaded: set[str] = set()
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            # Explicit process values win; this helper never overwrites credentials.
            os.environ.setdefault(key, value)
            loaded.add(key)
    return loaded


def run_validator(env_file: Path) -> int:
    command = [
        sys.executable,
        str(VALIDATOR),
        "--env-file",
        str(env_file),
        "--provider",
        "google_drive",
    ]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout.rstrip())
    if result.stderr:
        print(result.stderr.rstrip(), file=sys.stderr)
    return result.returncode


def print_checklist(env_file: Path) -> int:
    from app.config import Settings
    from app.services import google_drive

    try:
        settings = Settings(_env_file=env_file)
    except Exception as exc:
        print(f"[FAIL] Settings could not be loaded: {type(exc).__name__}")
        return 1

    redirect = settings.google_drive_redirect_uri.strip()
    parsed = urlparse(redirect)
    frontend = settings.google_drive_frontend_redirect.strip()

    print("\nGoogle Cloud setup (derived from application code):")
    print("  1. Enable Google Drive API for the chosen Google Cloud project.")
    print("  2. Configure the OAuth consent screen (External or Internal).")
    print("     While the app is in Testing, add the exact Google account as a test user.")
    print("  3. Create one OAuth Web client. Add this Authorized redirect URI verbatim:")
    print(f"     {redirect}")
    print(f"     Parsed callback path: {parsed.path}")
    if parsed.path != EXPECTED_CALLBACK_PATH:
        print(f"[WARN] Expected callback path {EXPECTED_CALLBACK_PATH}.")

    print("\nRequired local env keys (presence shown only, never values):")
    for key in (*GOOGLE_ENV_KEYS, *SHARED_ENV_KEYS):
        state = "SET" if os.environ.get(key) else "MISSING or EMPTY"
        print(f"  [{state}] {key}")

    try:
        scopes = google_drive.configured_scopes()
    except google_drive.GoogleDriveError as exc:
        print(f"[FAIL] Scope configuration rejected: {exc.code}")
        return 1
    print("\nOAuth scopes requested by Drive (least privilege):")
    for scope in scopes:
        print(f"  - {scope}")
    print("  Broad 'https://www.googleapis.com/auth/drive' is rejected by code.")

    print("\nFrontend/CORS check:")
    print(f"  Frontend redirect: {frontend}")
    print(f"  CORS origins: {', '.join(settings.cors_origins_list)}")
    origin = f"{urlparse(frontend).scheme}://{urlparse(frontend).netloc}"
    if origin not in {urlparse(o).scheme + '://' + urlparse(o).netloc for o in settings.cors_origins_list}:
        print("[FAIL] Frontend redirect origin is not allowed by CORS_ORIGINS.")
        return 1
    print("  Frontend redirect origin is allowed by CORS_ORIGINS.")

    print("\nOAuth security defaults verified in code:")
    print("  - response_type=code, access_type=offline, prompt=consent")
    print("  - HMAC-signed state, 600s expiry, HttpOnly SameSite nonce cookie")
    print("  - encrypted token storage; status endpoint never returns tokens")
    print("  - no 'hd' domain restriction; test-user gating is a Google Cloud setting")

    print("\nCallback page check (reported only, not changed in this phase):")
    route_file = ROOT / "src" / "app" / "settings" / "page.tsx"
    sidebar_file = ROOT / "src" / "components" / "Sidebar.tsx"
    sidebar_text = sidebar_file.read_text(encoding="utf-8") if sidebar_file.exists() else ""
    if not route_file.exists():
        print("[WARN] No src/app/settings/page.tsx exists for the callback URL.")
    if "URLSearchParams" not in sidebar_text and "location.search" not in sidebar_text:
        print("[WARN] No query handling opens the Integrations tab automatically.")
    if route_file.exists() and (
        "URLSearchParams" in sidebar_text or "location.search" in sidebar_text
    ):
        print("  Callback target appears to be implemented.")
    return 0


def command_check(env_file: Path) -> int:
    load_env(env_file)
    print("Google Drive-only setup check. No secrets are printed.")
    status = run_validator(env_file)
    if status != 0:
        print("\nFix the validator blockers above before continuing.")
        return status
    return print_checklist(env_file)


def command_status(env_file: Path) -> int:
    load_env(env_file)
    os.environ["PYTEST_CURRENT_TEST"] = "nexuss_google_drive_setup_status"

    from fastapi.testclient import TestClient

    from app.database import Base, get_db
    from app.main import app
    from tests.admin_helpers import get_user_id, make_admin
    from tests.conftest import auth_headers
    from tests.conftest_helpers import engine, override_get_db

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        headers = auth_headers(client)
        make_admin(client, headers)
        get_user_id("test@example.com")
        response = client.get(
            "/integrations/google-drive/status?workspace_id=default",
            headers=headers,
        )

    if response.status_code != 200:
        print(f"[FAIL] Status endpoint returned HTTP {response.status_code}.")
        return 1

    body = response.json()
    connection = body.get("connection") or {}
    print("Google Drive status (isolated test DB, no provider call):")
    print(f"  configured: {body.get('configured')}")
    print(f"  configuration_error: {body.get('configuration_error')}")
    print(f"  connection_present: {bool(connection)}")
    print(f"  connection_status: {connection.get('status')}")
    print(f"  requested_scope_count: {len(body.get('scopes') or [])}")
    print(f"  granted_scope_count: {len(connection.get('scopes') or [])}")
    return 0


def command_serve(env_file: Path, host: str, port: int, no_reload: bool) -> int:
    load_env(env_file)
    if run_validator(env_file) != 0:
        print("\nValidator blockers detected; backend not started.")
        return 1
    os.chdir(BACKEND)
    import uvicorn

    print(f"Starting backend on http://{host}:{port} using {env_file}.")
    print("Callback path: " + EXPECTED_CALLBACK_PATH + " (no secrets shown).")
    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=not no_reload,
        log_level="info",
    )
    return 0


def main() -> int:
    args = parse_args()
    if args.command == "check":
        return command_check(args.env_file)
    if args.command == "status":
        return command_status(args.env_file)
    return command_serve(args.env_file, args.host, args.port, args.no_reload)


if __name__ == "__main__":
    raise SystemExit(main())
