from __future__ import annotations

from kflow_api.config import DEV_BOOTSTRAP_EMAIL, DEV_BOOTSTRAP_PASSWORD, Settings


def test_defaults() -> None:
    settings = Settings()
    assert settings.env == "development"
    assert settings.database_url == "sqlite:///./data/kflow.db"
    assert settings.session_cookie_name == "kflow_session"
    assert settings.session_ttl_hours == 24 * 7
    assert settings.log_level == "INFO"
    # Development defaults to non-secure cookies so localhost http works.
    assert settings.secure_cookie is False
    assert settings.can_expose_password_links is True
    assert settings.resolved_log_format == "dev"


def test_env_prefix_reads_kflow_variables(monkeypatch) -> None:
    monkeypatch.setenv("KFLOW_ENV", "production")
    monkeypatch.setenv("KFLOW_DATABASE_URL", "sqlite:///./custom.db")
    monkeypatch.setenv("KFLOW_LOG_LEVEL", "DEBUG")

    settings = Settings()
    assert settings.env == "production"
    assert settings.database_url == "sqlite:///./custom.db"
    assert settings.log_level == "DEBUG"


def test_production_forces_secure_cookies_and_hides_links() -> None:
    settings = Settings(env="production", expose_password_links=True)
    assert settings.secure_cookie is True
    assert settings.can_expose_password_links is False

    dev = Settings(env="development", expose_password_links=True)
    assert dev.can_expose_password_links is True


def test_cookie_secure_override() -> None:
    assert Settings(env="development", cookie_secure=True).secure_cookie is True
    assert Settings(env="production", cookie_secure=False).secure_cookie is False


def test_log_format_resolves() -> None:
    assert Settings(env="development").resolved_log_format == "dev"
    assert Settings(env="production").resolved_log_format == "json"
    # Explicit choices always win.
    assert Settings(env="production", log_format="dev").resolved_log_format == "dev"
    assert Settings(env="development", log_format="json").resolved_log_format == "json"


def test_dev_bootstrap_fallback() -> None:
    dev = Settings(env="development")
    assert dev.resolved_bootstrap_email == DEV_BOOTSTRAP_EMAIL
    assert dev.resolved_bootstrap_password == DEV_BOOTSTRAP_PASSWORD
    assert dev.uses_dev_bootstrap is True

    # Explicit env/config always wins.
    explicit = Settings(env="development", bootstrap_email="a@example.com")
    assert explicit.resolved_bootstrap_email == "a@example.com"
    assert explicit.uses_dev_bootstrap is False

    # Test and production never get the dev constants.
    assert Settings(env="test").resolved_bootstrap_email == ""
    assert Settings(env="production").resolved_bootstrap_password == ""


def test_dev_bootstrap_constants_are_usable_passwords() -> None:
    from kflow_api.services.auth import hash_password, verify_password

    digest = hash_password(DEV_BOOTSTRAP_PASSWORD)
    assert verify_password(DEV_BOOTSTRAP_PASSWORD, digest)
    assert len(DEV_BOOTSTRAP_PASSWORD) >= 8
    assert "@" in DEV_BOOTSTRAP_EMAIL


def test_allowed_origins_parsing() -> None:
    settings = Settings(cors_origins=" http://a.com , http://b.com ,,")
    assert settings.allowed_origins == ["http://a.com", "http://b.com"]
    assert Settings().allowed_origins == []
