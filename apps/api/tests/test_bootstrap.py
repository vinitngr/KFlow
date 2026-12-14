from __future__ import annotations

from fastapi.testclient import TestClient

from kflow_api.bootstrap import create_app
from kflow_api.config import Settings

BASE_SETTINGS: dict[str, object] = {
    "env": "test",
    "database_url": "sqlite://",
    "bootstrap_email": "admin@example.com",
    "bootstrap_password": "bootstrap-pass-1",
    "bootstrap_name": "Admin",
}


def test_health_endpoint_is_public() -> None:
    app = create_app(Settings(**BASE_SETTINGS))
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"ok": True, "service": "kflow-api"}


def test_bootstrap_user_created_once(tmp_path) -> None:
    url = f"sqlite:///{tmp_path}/kflow.db"

    app = create_app(Settings(**{**BASE_SETTINGS, "database_url": url}))
    with TestClient(app) as first:
        login = first.post(
            "/api/auth/login",
            json={"email": "admin@example.com", "password": "bootstrap-pass-1"},
        )
        assert login.status_code == 200

    app = create_app(Settings(**{**BASE_SETTINGS, "database_url": url}))
    with TestClient(app) as second:
        from kflow_db import User

        with app.state.session_factory() as db:
            users = db.query(User).all()
            assert len(users) == 1


def test_create_app_without_bootstrap_leaves_no_user() -> None:
    app = create_app(Settings(env="test", database_url="sqlite://"))
    with TestClient(app) as client:
        from kflow_db import User

        with app.state.session_factory() as db:
            assert db.query(User).all() == []
        # The API still serves unauthenticated auth routes.
        assert client.get("/health").status_code == 200


def test_development_env_creates_dev_admin() -> None:
    app = create_app(Settings(env="development", database_url="sqlite://"))
    with TestClient(app) as client:
        from kflow_api.config import DEV_BOOTSTRAP_EMAIL, DEV_BOOTSTRAP_PASSWORD

        login = client.post(
            "/api/auth/login",
            json={"email": DEV_BOOTSTRAP_EMAIL, "password": DEV_BOOTSTRAP_PASSWORD},
        )
        assert login.status_code == 200
        assert login.json()["user"]["role"] == "Admin"


def test_sqlite_parent_directory_is_created(tmp_path) -> None:
    url = f"sqlite:///{tmp_path}/nested/deeper/kflow.db"
    app = create_app(Settings(env="test", database_url=url))
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
