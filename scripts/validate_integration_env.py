#!/usr/bin/env python3
"""Redacted local readiness check for Nexuss Education integrations.

Verifies env loading, redirect paths, frontend origins, signed state, token
encryption and required keys WITHOUT printing secrets. Never contacts a
provider and never modifies files.

Usage:
    python scripts/validate_integration_env.py [--env-file PATH]
                                             [--provider all|google_drive]

With no --env-file, checks backend/.env when present, otherwise process env.
Use --provider google_drive for a Google-only first connection.
Exit code 0 means all hard checks passed; 1 means a blocker was found.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.config import Settings  # noqa: E402

GOOGLE_CALLBACK_PATH = "/integrations/google-drive/oauth/callback"
OUTLOOK_CALLBACK_PATH = "/integrations/outlook/oauth/callback"

failures: list[str] = []
warnings: list[str] = []


def ok(message: str) -> None:
    print(f"[OK] {message}")


def fail(message: str) -> None:
    failures.append(message)
    print(f"[FAIL] {message}")


def warn(message: str) -> None:
    warnings.append(message)
    print(f"[WARN] {message}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--env-file",
        type=Path,
        default=None,
        help="Optional env file to validate (useful for dry runs).",
    )
    parser.add_argument(
        "--provider",
        choices=("all", "google_drive"),
        default="all",
        help="Validate all providers (default) or only Google Drive setup.",
    )
    return parser.parse_args()


def load_settings(env_file: Path | None) -> tuple[Settings, Path | None]:
    if env_file is None:
        default = BACKEND / ".env"
        env_file = default if default.exists() else None
    if env_file is not None and not env_file.exists():
        fail(f"Env file does not exist: {env_file}")
        return Settings(), None
    if env_file is None:
        warn("No backend/.env found; validating process environment only.")
        return Settings(), None
    try:
        return Settings(_env_file=env_file), env_file
    except Exception as exc:
        fail(f"Settings failed to load: {type(exc).__name__}")
        return Settings(), env_file


def check_secret_ignored(env_file: Path | None) -> None:
    if env_file is None:
        return
    try:
        env_file.resolve().relative_to(ROOT.resolve())
    except ValueError:
        warn("External env file skipped gitignore check.")
        return
    try:
        result = subprocess.run(
            ["git", "check-ignore", "-q", str(env_file)],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
    except OSError:
        warn("Could not run git check-ignore; verify .gitignore manually.")
        return
    if result.returncode == 0:
        ok("Env file is gitignored.")
    else:
        fail("Env file is NOT gitignored; do not store credentials in it.")


def check_required(settings: Settings, provider: str) -> None:
    required = {
        "GOOGLE_DRIVE_CLIENT_ID": settings.google_drive_client_id,
        "GOOGLE_DRIVE_CLIENT_SECRET": settings.google_drive_client_secret,
        "GOOGLE_DRIVE_REDIRECT_URI": settings.google_drive_redirect_uri,
    }
    if provider == "all":
        required.update(
            {
                "MICROSOFT_OUTLOOK_CLIENT_ID": settings.microsoft_outlook_client_id,
                "MICROSOFT_OUTLOOK_CLIENT_SECRET": settings.microsoft_outlook_client_secret,
                "MICROSOFT_OUTLOOK_REDIRECT_URI": settings.microsoft_outlook_redirect_uri,
            }
        )
    missing = [name for name, value in required.items() if not value]
    if missing:
        fail("Missing required credentials/config: " + ", ".join(missing))
    else:
        label = "all provider" if provider == "all" else "Google Drive"
        ok(f"All required {label} credential keys are present.")

    if settings.environment.lower() == "production":
        prod_required = {
            "OTP_SECRET_KEY": settings.otp_secret_key,
            "API_KEY_ENCRYPTION_KEY": settings.api_key_encryption_key,
        }
        prod_missing = [name for name, value in prod_required.items() if not value]
        if prod_missing:
            fail("Production requires: " + ", ".join(prod_missing))
        else:
            ok("Production secret requirements are present.")
    else:
        warn("Development mode: real tokens must not be stored with fallback secrets.")


def check_redirect_path(name: str, value: str, expected: str) -> None:
    parsed = urlparse(value or "")
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        fail(f"{name} is not an absolute http(s) URL.")
    elif parsed.path != expected:
        fail(f"{name} path must be exactly {expected}.")
    else:
        ok(f"{name} uses {expected}.")


def _origin(url: str) -> str:
    parsed = urlparse(url or "")
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ""
    return f"{parsed.scheme}://{parsed.netloc}".rstrip("/")


def check_frontend(settings: Settings, name: str, value: str) -> None:
    parsed = urlparse(value or "")
    if parsed.path != "/settings" or "tab=integrations" not in parsed.query:
        fail(f"{name} must point to /settings?tab=integrations.")
        return
    allowed = {_origin(origin) for origin in settings.cors_origins_list}
    if not _origin(value) or _origin(value) not in allowed:
        fail(f"{name} origin is not present in CORS_ORIGINS.")
    else:
        ok(f"{name} passes frontend redirect validation.")


def check_shared_security() -> None:
    try:
        from app.services import google_drive
        from app.services.key_crypto import decrypt_api_key, encrypt_api_key

        state, nonce = google_drive.create_state(
            "user-check", "workspace-check", provider="google_drive"
        )
        payload = google_drive.verify_state(
            state, nonce, expected_provider="google_drive"
        )
        if payload.get("provider") != "google_drive":
            fail("Signed OAuth state did not round-trip.")
        else:
            ok("Signed OAuth state round-trip succeeded.")
        try:
            google_drive.verify_state(
                state + "x", nonce, expected_provider="google_drive"
            )
            fail("Tampered OAuth state was accepted.")
        except Exception:
            ok("Tampered OAuth state was rejected.")

        plaintext = "nexuss-readiness-check-not-a-secret"
        ciphertext = encrypt_api_key(plaintext)
        if ciphertext == plaintext or decrypt_api_key(ciphertext) != plaintext:
            fail("Token encryption round-trip failed.")
        else:
            ok("Token encryption round-trip succeeded.")
    except Exception as exc:
        fail(f"Shared security check could not run: {type(exc).__name__}")


def main() -> int:
    args = parse_args()
    settings, env_file = load_settings(args.env_file)
    print(f"Provider scope: {args.provider}")
    print(f"Env source: {env_file if env_file else 'process environment'}")
    check_secret_ignored(env_file)
    check_required(settings, args.provider)
    check_redirect_path(
        "GOOGLE_DRIVE_REDIRECT_URI",
        settings.google_drive_redirect_uri,
        GOOGLE_CALLBACK_PATH,
    )
    check_frontend(
        settings,
        "GOOGLE_DRIVE_FRONTEND_REDIRECT",
        settings.google_drive_frontend_redirect,
    )
    if args.provider == "all":
        check_redirect_path(
            "MICROSOFT_OUTLOOK_REDIRECT_URI",
            settings.microsoft_outlook_redirect_uri,
            OUTLOOK_CALLBACK_PATH,
        )
        check_frontend(
            settings,
            "MICROSOFT_OUTLOOK_FRONTEND_REDIRECT",
            settings.microsoft_outlook_frontend_redirect,
        )
    else:
        print("[SKIP] Outlook checks skipped for Google Drive-only validation.")
    check_shared_security()
    print(f"\nSummary: {len(failures)} blocker(s), {len(warnings)} warning(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
