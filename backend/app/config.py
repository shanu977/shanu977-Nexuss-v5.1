import json
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root = directory containing the `app` package (i.e. backend/).
# Used so relative credential paths always resolve against the backend
# project directory, regardless of the process working directory.
BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # "development" (default) or "production". Production enforces that real
    # secrets are provided and refuses to start with weak defaults.
    environment: str = "development"

    database_url: str = "sqlite:///./chatbot_local.db"
    database_sslmode: str = "require"
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_recycle: int = 1800
    # Seconds to wait before giving up on establishing a PostgreSQL connection.
    # psycopg2 otherwise blocks forever on an unreachable host, which can stall
    # background workers (e.g. retention cleanup) during a transient outage.
    database_connect_timeout: int = 10

    # Secret used to encrypt user API keys at rest (Fernet). A long random
    # string is required in production; development falls back to a local key.
    api_key_encryption_key: str = Field(
        default="", validation_alias="API_KEY_ENCRYPTION_KEY"
    )

    # Firebase Admin SDK credentials
    firebase_project_id: str = Field(default="", validation_alias="FIREBASE_PROJECT_ID")
    firebase_client_email: str = Field(default="", validation_alias="FIREBASE_CLIENT_EMAIL")
    firebase_private_key: str = Field(default="", validation_alias="FIREBASE_PRIVATE_KEY")
    firebase_credentials_path: str = Field(default="", validation_alias="FIREBASE_CREDENTIALS_PATH")

    # Secret key used for signing OTP email verification tickets
    otp_secret_key: str = Field(default="dev-otp-secret-key-change-in-prod", validation_alias="OTP_SECRET_KEY")

    # Admin identity configuration (defaults for the single configured Admin).
    # These may be overridden via environment variables ADMIN_EMAIL and ADMIN_NAME
    # so the account can be located even when the email/name in the DB differs
    # from the defaults (e.g. after a profile update).
    admin_email: str = Field(
        default="pillishanu5@gmail.com", validation_alias="ADMIN_EMAIL"
    )
    admin_name: str = Field(
        default="shanmuk", validation_alias="ADMIN_NAME"
    )

    # SMTP settings for delivering OTP verification emails. Credentials are
    # read from the environment and never hardcoded, logged, or exposed to the
    # client. When unset, delivery is disabled and /auth/otp/send returns a
    # safe error instead of claiming success.
    smtp_host: str = Field(default="", validation_alias="SMTP_HOST")
    smtp_port: int = Field(default=587, validation_alias="SMTP_PORT")
    smtp_username: str = Field(default="", validation_alias="SMTP_USERNAME")
    smtp_password: str = Field(default="", validation_alias="SMTP_PASSWORD")
    smtp_from_email: str = Field(default="", validation_alias="SMTP_FROM_EMAIL")
    smtp_from_name: str = Field(default="", validation_alias="SMTP_FROM_NAME")

    # Resend (HTTPS email API) settings. When RESEND_API_KEY is set, OTP emails
    # are delivered over HTTPS via Resend instead of SMTP. HTTPS egress works on
    # all Railway plans, whereas outbound SMTP (ports 25/465/587/2525) is blocked
    # on free/Hobby plans. RESEND_FROM_EMAIL must be on a domain verified in the
    # Resend dashboard (e.g. noreply@nexuss.in).
    resend_api_key: str = Field(default="", validation_alias="RESEND_API_KEY")
    resend_from_email: str = Field(default="", validation_alias="RESEND_FROM_EMAIL")
    resend_from_name: str = Field(default="", validation_alias="RESEND_FROM_NAME")

    # Rate-limiter client identity. Default (false): X-Forwarded-For is trusted
    # ONLY when the socket peer is a private/internal address (i.e. behind a
    # proxy such as Railway's ingress), so a client reaching a public port
    # directly cannot spoof its identity to bypass the limiter. Set to true to
    # trust X-Forwarded-For unconditionally (only needed when the proxy does not
    # present a private peer address).
    trust_proxy_headers: bool = False

    retention_days: int = 4
    cleanup_interval_hours: int = 1

    # AI provider (server-side, dev). Never commit a real key.
    groq_api_key: str = Field(default="gsk_dev_default_key", validation_alias="GROQ_API_KEY")
    ai_model: str = "openai/gpt-oss-120b"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    ai_max_tokens: int = 1024
    # Seconds a provider is skipped after a rate limit (used when the provider
    # does not return a Retry-After / reset hint).
    ai_fallback_cooldown_seconds: int = 30
    # Hard wall-clock budget for the ENTIRE provider fallback chain (seconds).
    # Each candidate attempt is capped by the remaining budget, so a request can
    # never hang across multiple sequential provider waits. Keep this under the
    # client's request timeout so a slow-but-successful reply is still delivered
    # instead of the client aborting first (which wastes the AI call).
    ai_total_deadline_seconds: float = 90.0

    # Browser origins allowed to call this backend (CORS). Kept as a plain
    # string so Pydantic Settings never attempts to JSON-decode the variable
    # before our own parser runs (a bare URL like "https://app.example.com"
    # is not valid JSON and crashed startup with SettingsError). Split into a
    # list via the cors_origins_list property. Override in production with the
    # CORS_ORIGINS env var: comma-separated values, or a JSON list for
    # backward compatibility. Whitespace, trailing slashes and duplicates are
    # normalized away when parsing.
    cors_origins: str = Field(
        default=(
            "http://localhost:3000,http://localhost:3001,http://localhost:8080,"
            "https://www.nexuss.in,https://nexuss.in,https://shanu977-nexuss-v5-1.vercel.app"
        ),
    )

    # Google Drive Native API Plugin (Phase B).
    # Placeholders only: no real OAuth client credentials are committed and no
    # environment variable is modified by the implementation. Configure these
    # in the deployment environment with a Google Cloud OAuth client whose
    # authorized redirect URI exactly matches google_drive_redirect_uri.
    google_drive_client_id: str = Field(
        default="", validation_alias="GOOGLE_DRIVE_CLIENT_ID"
    )
    google_drive_client_secret: str = Field(
        default="", validation_alias="GOOGLE_DRIVE_CLIENT_SECRET"
    )
    google_drive_redirect_uri: str = Field(
        default="", validation_alias="GOOGLE_DRIVE_REDIRECT_URI"
    )
    google_drive_frontend_redirect: str = Field(
        default="https://www.nexuss.in/settings?tab=integrations",
        validation_alias="GOOGLE_DRIVE_FRONTEND_REDIRECT",
    )
    # Optional comma/space separated override. The plugin refuses broad
    # `drive` access and always requires metadata.readonly + a content scope.
    google_drive_scopes: str = Field(
        default="", validation_alias="GOOGLE_DRIVE_SCOPES"
    )

    # Microsoft Outlook Native API Plugin (Phase E).
    # Placeholders only: no real OAuth client credentials are committed and no
    # environment variable is modified by the implementation. Configure a
    # Microsoft Entra app whose redirect URI exactly matches
    # microsoft_outlook_redirect_uri. Scopes are intentionally not configurable
    # so a deployment cannot silently broaden mailbox access.
    microsoft_outlook_client_id: str = Field(
        default="", validation_alias="MICROSOFT_OUTLOOK_CLIENT_ID"
    )
    microsoft_outlook_client_secret: str = Field(
        default="", validation_alias="MICROSOFT_OUTLOOK_CLIENT_SECRET"
    )
    microsoft_outlook_tenant_id: str = Field(
        default="common", validation_alias="MICROSOFT_OUTLOOK_TENANT_ID"
    )
    microsoft_outlook_redirect_uri: str = Field(
        default="", validation_alias="MICROSOFT_OUTLOOK_REDIRECT_URI"
    )
    microsoft_outlook_frontend_redirect: str = Field(
        default="https://www.nexuss.in/settings?tab=integrations",
        validation_alias="MICROSOFT_OUTLOOK_FRONTEND_REDIRECT",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def cors_origins_to_string(cls, v):
        # Programmatic callers (and tests) may pass a real list; normalize it
        # to a comma-separated string before storing.
        if isinstance(v, (list, tuple)):
            return ",".join(str(x) for x in v)
        return v

    @property
    def cors_origins_list(self) -> List[str]:
        raw = self.cors_origins
        if isinstance(raw, (list, tuple)):
            items = list(raw)
        elif isinstance(raw, str):
            raw = raw.strip()
            if raw.startswith("["):
                try:
                    items = json.loads(raw)
                except Exception:
                    items = raw.split(",")
            else:
                items = raw.split(",")
        elif raw is None:
            items = []
        else:
            items = [raw]

        # Always include the core production frontend origins so production
        # traffic is never rejected if an env var specifies auxiliary origins.
        items.extend([
            "https://www.nexuss.in",
            "https://nexuss.in",
        ])

        normalized: List[str] = []
        for item in items:
            item = str(item).strip().rstrip("/")
            if item and item not in normalized:
                normalized.append(item)
        return normalized

    @field_validator("firebase_credentials_path", mode="after")
    @classmethod
    def resolve_firebase_credentials_path(cls, v):
        """Resolve a relative credentials path against the backend project
        directory (not the process CWD). Absolute and root-relative paths
        (e.g. /path/to/key.json) are passed through unchanged."""
        if not v:
            return v
        p = Path(v)
        if p.is_absolute() or v.startswith(("/", "\\")):
            return v
        return str(BACKEND_DIR / v)

    @model_validator(mode="after")
    def enforce_production_security(self):
        """Fail fast in production instead of silently running with insecure
        defaults. In development the dev fallbacks are fine for local use."""
        if self.environment != "production":
            return self

        problems: List[str] = []

        if not self.database_url or self.database_url.startswith("sqlite"):
            problems.append(
                "DATABASE_URL must point to a PostgreSQL database in production "
                "(the bundled SQLite fallback is development-only)."
            )

        if not self.api_key_encryption_key:
            problems.append(
                "API_KEY_ENCRYPTION_KEY must be set to a long random string "
                "used to encrypt user API keys at rest."
            )

        if (
            not self.otp_secret_key
            or self.otp_secret_key == "dev-otp-secret-key-change-in-prod"
        ):
            problems.append(
                "OTP_SECRET_KEY must be set to a strong random secret in "
                "production (it signs the email-verification JWT that lets a "
                "user set a password on an account)."
            )

        has_firebase_creds = bool(
            self.firebase_credentials_path
            or (
                self.firebase_project_id
                and self.firebase_client_email
                and self.firebase_private_key
            )
        )
        if not has_firebase_creds:
            problems.append(
                "Firebase Admin credentials are required in production "
                "(FIREBASE_CREDENTIALS_PATH or FIREBASE_PROJECT_ID + "
                "FIREBASE_CLIENT_EMAIL + FIREBASE_PRIVATE_KEY). Without them "
                "every authenticated request will fail."
            )

        local_origins = [
            o for o in self.cors_origins_list
            if "localhost" in o or "127.0.0.1" in o
        ]
        if local_origins:
            problems.append(
                f"CORS_ORIGINS contains localhost/127.0.0.1 entries "
                f"which are invalid in production: {local_origins}"
            )

        if problems:
            raise ValueError(
                "Insecure production configuration. Fix the following before starting:\n  - "
                + "\n  - ".join(problems)
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
