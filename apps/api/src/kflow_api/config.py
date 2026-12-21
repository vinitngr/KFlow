from __future__ import annotations

from pathlib import Path

from pydantic import AliasChoices, BaseModel, EmailStr, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# One env file for the whole repo: <repo>/.env. Resolved from this file's
# location, not the CWD, so `just api` (which cds into apps/api) and a
# manually-run uvicorn from the repo root both load the same values.
REPO_ROOT = Path(__file__).resolve().parents[4]
ENV_FILE = REPO_ROOT / ".env"


class Settings(BaseSettings):
    """Server-only configuration. Never expose these values to the dashboard."""

    model_config = SettingsConfigDict(
        env_prefix="KFLOW_",
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    env: str = "development"
    database_url: str = "sqlite:///./data/kflow.db"
    auto_create_tables: bool = True
    log_level: str = "INFO"
    # "dev" | "json"; empty = auto (dev locally, json in production)
    log_format: str = ""

    # Workspace seeds. The DB row is the source of truth after first boot;
    # these only fill the row the very first time.
    workspace_name: str = "Kflow"
    # Empty by default: never invent a recipient domain. Set a real inbox in
    # Settings → General (or KFLOW_SUPPORT_EMAIL) before anything falls back to it.
    support_email: str = ""
    email_from_name: str = "Kipps Support"
    email_from_address: str = ""

    session_cookie_name: str = "kflow_session"
    session_ttl_hours: int = 24 * 7
    cookie_secure: bool | None = None
    password_token_ttl_minutes: int = 60
    expose_password_links: bool = True

    public_url: str = "http://localhost:3000"
    cors_origins: str = ""

    # Signs per-recipient action links (open/claim, mark resolved) in
    # escalation emails. Required in production; local dev uses a stable
    # throwaway fallback so links survive server reloads. Server-only.
    email_link_secret: str = ""
    email_link_ttl_hours: int = 72

    # Legacy/fallback Brevo credential. New setups store a write-only key in
    # workspace email settings; this remains for existing deployments.
    brevo_api_key: str = ""
    # Inbound credential Kipps uses to call KFlow's tools API. DB keys
    # (Settings → Integrations) take precedence when one exists.
    kipps_tool_key: str = Field(default="", validation_alias="KIPPS_TOOL_KEY")

    # Outbound Kipps contacts mirror. Empty token disables mirroring entirely;
    # local tag/contact writes never fail because Kipps is unavailable.
    kipps_api_base_url: str = Field(
        default="https://backend.kipps.ai",
        validation_alias=AliasChoices("KIPPS_API_BASE_URL", "KFLOW_KIPPS_API_BASE_URL"),
    )
    kipps_api_token: str = Field(
        default="",
        validation_alias=AliasChoices("KIPPS_API_TOKEN", "KIPPS_API_KEY", "KIPPS"),
    )
    kipps_api_timeout_ms: int = Field(
        default=10000,
        validation_alias=AliasChoices(
            "KIPPS_API_TIMEOUT_MS", "KFLOW_KIPPS_API_TIMEOUT_MS"
        ),
    )
    kipps_api_max_retries: int = Field(
        default=2,
        validation_alias=AliasChoices(
            "KIPPS_API_MAX_RETRIES", "KFLOW_KIPPS_API_MAX_RETRIES"
        ),
    )
    kipps_contact_sync_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices(
            "KIPPS_CONTACT_SYNC_ENABLED", "KFLOW_KIPPS_CONTACT_SYNC_ENABLED"
        ),
    )
    kipps_agent_uuid: str = Field(default="", validation_alias="KIPPS_AGENT_UUID")
    kipps_whatsapp_number: str = Field(default="", validation_alias="KIPPS_WHATSAPP_NUMBER")

    @property
    def kipps_api_timeout_seconds(self) -> float:
        return max(0.1, self.kipps_api_timeout_ms / 1000)

    # Read-only values surfaced in Settings → Integrations.
    kipps_inbox_url: str = "https://app.kipps.ai/whatsapp-logs?phone=number"
    api_public_url: str = "http://localhost:8000"

    # Optional: a fixed first-run claim token (Rancher-style bootstrap).
    # Leave empty and the server generates a random one when the workspace
    # has no Owner yet. The URL is printed to the API log on boot.
    bootstrap_token: str = ""

    @property
    def is_production(self) -> bool:
        return self.env.lower() == "production"

    @property
    def is_development(self) -> bool:
        return self.env.lower() == "development"

    @property
    def resolved_log_format(self) -> str:
        if self.log_format in {"dev", "json"}:
            return self.log_format
        return "json" if self.is_production else "dev"

    @property
    def resolved_database_url(self) -> str:
        """Anchor relative SQLite paths at the repo root, like ENV_FILE.

        `just api` cds into apps/api, so a bare `./data/kflow.db` would land
        somewhere else depending on where the server was launched. Root-anchored
        keeps one database per checkout no matter the CWD. Absolute paths,
        `sqlite://` (memory) and non-SQLite URLs pass through untouched.
        """
        url = self.database_url
        if url.startswith("sqlite:///"):
            path = url.removeprefix("sqlite:///")
            if path and not path.startswith("/"):
                return f"sqlite:///{REPO_ROOT / path}"
        return url

    @property
    def secure_cookie(self) -> bool:
        return self.is_production if self.cookie_secure is None else self.cookie_secure

    @property
    def can_expose_password_links(self) -> bool:
        return self.expose_password_links and not self.is_production

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def payment_webhook_url(self) -> str:
        """Inbound endpoint the payment gateway calls (docs/payments.md)."""
        return f"{self.api_public_url.rstrip('/')}/api/payments/webhook"
