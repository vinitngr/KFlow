from __future__ import annotations

from kflow_api.config import Settings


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


def test_bootstrap_token_is_optional_and_random_by_default() -> None:
    # Empty by default: the server generates a random claim token per DB.
    assert Settings(env="production").bootstrap_token == ""
    # Operators can pin one for automated setups.
    assert Settings(env="production", bootstrap_token="fixed").bootstrap_token == "fixed"


def test_allowed_origins_parsing() -> None:
    settings = Settings(cors_origins=" http://a.com , http://b.com ,,")
    assert settings.allowed_origins == ["http://a.com", "http://b.com"]
    assert Settings().allowed_origins == []
