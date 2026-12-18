from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD


def test_admin_routes_require_a_session(client: TestClient) -> None:
    response = client.get("/api/admin/health")
    assert response.status_code == 401

    body = response.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "UNAUTHORIZED"
    assert body["error"]["requestId"]


def test_invite_requires_a_session(client: TestClient) -> None:
    response = client.post(
        "/api/admin/team",
        json={"email": "new@example.com", "name": "New Person", "role": "Mentor"},
    )
    assert response.status_code == 401


def test_login_me_logout(admin_client: TestClient) -> None:
    me = admin_client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == ADMIN_EMAIL

    logout = admin_client.post("/api/auth/logout")
    assert logout.status_code == 200

    after = admin_client.get("/api/auth/me")
    assert after.status_code == 401
    assert after.json()["error"]["code"] == "UNAUTHORIZED"


def test_logout_revokes_the_session_row(admin_client: TestClient) -> None:
    raw_cookie = admin_client.cookies.get("kflow_session")
    assert raw_cookie
    assert admin_client.post("/api/auth/logout").status_code == 200

    from kflow_api.services.auth import hash_token
    from kflow_db import AuthSession

    with admin_client.app.state.session_factory() as db:
        row = db.query(AuthSession).filter(AuthSession.token_hash == hash_token(raw_cookie)).one()
        assert row.revoked_at is not None


def test_login_rejects_bad_password(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login",
        json={"email": ADMIN_EMAIL, "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_login_token_is_hashed_at_rest(admin_client: TestClient) -> None:
    raw_cookie = admin_client.cookies.get("kflow_session")
    assert raw_cookie

    with admin_client.app.state.session_factory() as db:
        from kflow_db import AuthSession

        rows = db.query(AuthSession).all()
        assert len(rows) == 1
        assert rows[0].token_hash != raw_cookie
        assert len(rows[0].token_hash) == 64


def test_validation_error_envelope(client: TestClient) -> None:
    response = client.post("/api/auth/login", json={"email": "not-an-email"})
    assert response.status_code == 422
    body = response.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["details"]
