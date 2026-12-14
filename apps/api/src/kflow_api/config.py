from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict

# Development-only fallback credentials. They let the first `just api` boot
# create an admin with zero configuration. Never used in production: set
# KFLOW_BOOTSTRAP_EMAIL / KFLOW_BOOTSTRAP_PASSWORD there instead. Rotate or
# remove these before the first real deployment.
DEV_BOOTSTRAP_EMAIL = "admin@kflow.dev"
DEV_BOOTSTRAP_PASSWORD = "kflow-dev-2026"


class Settings(BaseSettings):
    """Server-only configuration. Never expose these values to the dashboard."""

    model_config = SettingsConfigDict(
        env_prefix="KFLOW_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    database_url: str = "sqlite:///./data/kflow.db"
    auto_create_tables: bool = True
    log_level: str = "INFO"
    # "dev" | "json"; empty = auto (dev locally, json in production)
    log_format: str = ""

    session_cookie_name: str = "kflow_session"
    session_ttl_hours: int = 24 * 7
    cookie_secure: bool | None = None
    password_token_ttl_minutes: int = 60
    expose_password_links: bool = True

    public_url: str = "http://localhost:3000"
    cors_origins: str = ""

    # Optional first-run account. Leave blank in committed env files.
    bootstrap_email: str = ""
    bootstrap_password: str = ""
    bootstrap_name: str = "Admin"
    bootstrap_role: str = "Admin"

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
    def resolved_bootstrap_email(self) -> str:
        """Email of the first-run admin; falls back to dev constants in development only."""
        if self.bootstrap_email:
            return self.bootstrap_email
        return DEV_BOOTSTRAP_EMAIL if self.is_development else ""

    @property
    def resolved_bootstrap_password(self) -> str:
        if self.bootstrap_password:
            return self.bootstrap_password
        return DEV_BOOTSTRAP_PASSWORD if self.is_development else ""

    @property
    def uses_dev_bootstrap(self) -> bool:
        return not self.bootstrap_email and self.is_development

    @property
    def secure_cookie(self) -> bool:
        return self.is_production if self.cookie_secure is None else self.cookie_secure

    @property
    def can_expose_password_links(self) -> bool:
        return self.expose_password_links and not self.is_production

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
