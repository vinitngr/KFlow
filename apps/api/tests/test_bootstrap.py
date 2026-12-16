from __future__ import annotations

from fastapi.testclient import TestClient

from kflow_api.bootstrap import create_app
from kflow_api.config import Settings

BASE_SETTINGS: dict[str, object] = {
    "env": "test",
    "database_url": "sqlite://",
}


def _claim_token(app) -> str:
    from kflow_db import BootstrapState

    with app.state.session_factory() as db:
        pending = db.get(BootstrapState, 1)
        assert pending is not None
        return pending.token


def claim_owner(client: TestClient, token: str, email: str = "owner@example.com") -> object:
    return client.post(
        "/api/auth/claim-owner",
        json={"token": token, "email": email, "name": "Owner", "password": "owner-password-1"},
    )


def test_health_endpoint_is_public() -> None:
    app = create_app(Settings(**BASE_SETTINGS))
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"ok": True, "service": "kflow-api"}


def test_first_run_persists_the_claim_token(tmp_path) -> None:
    """Rancher-style bootstrap: the same URL keeps working across restarts
    against the same database; only claiming (or deleting the DB) ends it."""
    url = f"sqlite:///{tmp_path}/kflow.db"

    app = create_app(Settings(**{**BASE_SETTINGS, "database_url": url}))
    with TestClient(app) as first:
        token = _claim_token(app)
        assert first.get("/health").status_code == 200

    app = create_app(Settings(**{**BASE_SETTINGS, "database_url": url}))
    with TestClient(app) as second:
        from kflow_db import BootstrapState, User

        with app.state.session_factory() as db:
            # No user until someone claims, but the token is unchanged.
            assert db.query(User).all() == []
            assert db.get(BootstrapState, 1).token == token
        assert second.get("/api/auth/claim-owner", params={"token": token}).json()["valid"] is True


def test_claim_creates_the_owner_and_consumes_the_token(tmp_path) -> None:
    url = f"sqlite:///{tmp_path}/kflow.db"
    app = create_app(Settings(**{**BASE_SETTINGS, "database_url": url}))
    with TestClient(app) as client:
        token = _claim_token(app)
        response = claim_owner(client, token)
        assert response.status_code == 200, response.text
        assert response.json()["user"]["role"] == "Owner"
        # The claim response is a live session.
        assert client.get("/api/auth/me").json()["user"]["role"] == "Owner"

        # The token is gone: the same link can never claim again.
        from kflow_db import BootstrapState

        with app.state.session_factory() as db:
            assert db.get(BootstrapState, 1) is None
        assert client.get("/api/auth/claim-owner", params={"token": token}).json()["valid"] is False
        again = claim_owner(client, token, email="second@example.com")
        assert again.status_code == 410

    # A restart against the claimed database never reprints a token.
    app = create_app(Settings(**{**BASE_SETTINGS, "database_url": url}))
    with TestClient(app):
        from kflow_db import BootstrapState

        with app.state.session_factory() as db:
            assert db.get(BootstrapState, 1) is None


def test_a_fresh_database_gets_a_fresh_token(tmp_path) -> None:
    """Deleting the DB file (or pointing elsewhere) starts the whole flow over."""
    first = f"sqlite:///{tmp_path}/one.db"
    second = f"sqlite:///{tmp_path}/two.db"
    app = create_app(Settings(**{**BASE_SETTINGS, "database_url": first}))
    token_one = _claim_token(app)
    app = create_app(Settings(**{**BASE_SETTINGS, "database_url": second}))
    token_two = _claim_token(app)
    assert token_one != token_two


def test_create_app_with_empty_db_still_serves_public_routes() -> None:
    app = create_app(Settings(**BASE_SETTINGS))
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.post("/api/auth/forgot-password", json={"email": "x@example.com"}).status_code == 200


def test_fixed_bootstrap_token_is_honoured(tmp_path) -> None:
    """Operators can pin the claim token (automated setups)."""
    url = f"sqlite:///{tmp_path}/kflow.db"
    app = create_app(Settings(**{**BASE_SETTINGS, "database_url": url, "bootstrap_token": "fixed-token-0123456789"}))
    with TestClient(app) as client:
        assert _claim_token(app) == "fixed-token-0123456789"
        assert client.get("/api/auth/claim-owner", params={"token": "fixed-token-0123456789"}).json()["valid"] is True


def test_sqlite_parent_directory_is_created(tmp_path) -> None:
    url = f"sqlite:///{tmp_path}/nested/deeper/kflow.db"
    app = create_app(Settings(env="test", database_url=url))
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200


def test_sqlite_migration_adds_course_demo_columns(tmp_path) -> None:
    """Dev databases created before the demo policy existed are patched at boot."""
    from sqlalchemy import create_engine, text

    url = f"sqlite:///{tmp_path}/kflow.db"
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE courses (id VARCHAR(36) PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE demo_joiners (id VARCHAR(36) PRIMARY KEY)"))
    engine.dispose()

    create_app(Settings(**{**BASE_SETTINGS, "database_url": url}))

    engine = create_engine(url)
    with engine.connect() as conn:
        course_columns = {row[1] for row in conn.execute(text("PRAGMA table_info(courses)"))}
        joiner_columns = {row[1] for row in conn.execute(text("PRAGMA table_info(demo_joiners)"))}
        asset_columns = {row[1] for row in conn.execute(text("PRAGMA table_info(course_assets)"))}
    engine.dispose()

    assert {
        "demo_enabled",
        "demo_max_per_learner",
        "demo_capacity",
        "demo_meet_url",
        "demo_next_session",
        "last_meet_sync_at",
        "org_id",
    } <= course_columns
    assert "note" in joiner_columns
    assert "description" in asset_columns


def test_default_org_is_seeded_and_used_by_created_rows(admin_client: TestClient) -> None:
    from kflow_db import (
        DEFAULT_ORG_ID,
        Contact,
        Course,
        Organization,
        User,
        WorkspaceSettings,
    )

    from tests.course_fixtures import create_course

    course = create_course(admin_client, publish=True)
    with admin_client.app.state.session_factory() as db:
        org = db.get(Organization, DEFAULT_ORG_ID)
        assert org is not None
        assert org.id == DEFAULT_ORG_ID
        assert db.query(Organization).count() == 1

        user = db.query(User).first()
        assert user is not None and user.org_id == DEFAULT_ORG_ID
        settings = db.query(WorkspaceSettings).first()
        assert settings is not None and settings.org_id == DEFAULT_ORG_ID
        stored_course = db.query(Course).filter(Course.title == course["title"]).one()
        assert stored_course.org_id == DEFAULT_ORG_ID
        assert db.query(Contact).count() == 0
