from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from kflow_api.bootstrap import create_app
from kflow_api.config import Settings
from kflow_db import BootstrapState

ADMIN_EMAIL = "owner@example.com"
ADMIN_PASSWORD = "correct-horse-battery"


@pytest.fixture()
def client() -> Iterator[TestClient]:
    settings = Settings(
        # Hermetic tests: never read apps/api/.env or inherited env for secrets.
        _env_file=None,
        env="test",
        database_url="sqlite://",
        auto_create_tables=True,
        expose_password_links=True,
        public_url="http://localhost:3000",
        session_cookie_name="kflow_session",
        session_ttl_hours=1,
        password_token_ttl_minutes=5,
        brevo_api_key="",
        kipps_tool_key="",
        kipps_api_token="",
        kipps_contact_sync_enabled=False,
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def admin_client(client: TestClient) -> TestClient:
    """The signed-in Owner, created through the real first-run claim flow."""
    with client.app.state.session_factory() as db:
        pending = db.get(BootstrapState, 1)
        assert pending is not None, "a fresh workspace must print a claim token"
        token = pending.token
    response = client.post(
        "/api/auth/claim-owner",
        json={"token": token, "email": ADMIN_EMAIL, "name": "Admin", "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return client
