from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD

MEMBER_EMAIL = "account-member@example.com"
MEMBER_PASSWORD = "member-password-1"


@pytest.fixture()
def member_client(admin_client: TestClient) -> TestClient:
    invite = admin_client.post(
        "/api/admin/team",
        json={"email": MEMBER_EMAIL, "name": "Member Person", "role": "Member"},
    )
    assert invite.status_code == 200, invite.text
    token = re.search(r"token=([\w-]+)", invite.json()["setupUrl"]).group(1)
    assert (
        admin_client.post(
            "/api/auth/setup-password", json={"token": token, "password": MEMBER_PASSWORD}
        ).status_code
        == 200
    )
    admin_client.post("/api/auth/logout")
    assert (
        admin_client.post(
            "/api/auth/login", json={"email": MEMBER_EMAIL, "password": MEMBER_PASSWORD}
        ).status_code
        == 200
    )
    return admin_client


def test_me_includes_profile_and_workspace(admin_client: TestClient) -> None:
    body = admin_client.get("/api/auth/me").json()
    user = body["user"]
    assert user["isActive"] is True
    assert user["createdAt"] is not None
    assert user["lastLoginAt"] is not None
    assert body["workspace"]["name"]
    assert body["workspace"]["logoUrl"] is None  # no logo uploaded yet


def test_me_requires_a_session(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401


def test_user_can_update_own_name(client: TestClient, member_client: TestClient) -> None:
    response = member_client.patch("/api/auth/me", json={"name": "Renamed Member"})
    assert response.status_code == 200, response.text
    assert response.json()["user"]["name"] == "Renamed Member"

    me = member_client.get("/api/auth/me").json()
    assert me["user"]["name"] == "Renamed Member"


def test_profile_update_validates_name(client: TestClient, member_client: TestClient) -> None:
    assert member_client.patch("/api/auth/me", json={"name": ""}).status_code == 422
    assert member_client.patch("/api/auth/me", json={"name": "x" * 121}).status_code == 422


def test_sessions_listing_marks_the_current_one(client: TestClient, member_client: TestClient) -> None:
    member_client.post("/api/auth/login", json={"email": MEMBER_EMAIL, "password": MEMBER_PASSWORD})
    body = member_client.get("/api/auth/sessions").json()
    sessions = body["sessions"]
    assert len(sessions) >= 1
    assert sum(1 for session in sessions if session["current"]) == 1


def test_revoke_one_session(client: TestClient, member_client: TestClient) -> None:
    member_client.post("/api/auth/login", json={"email": MEMBER_EMAIL, "password": MEMBER_PASSWORD})
    sessions = member_client.get("/api/auth/sessions").json()["sessions"]
    target = next(s for s in sessions if not s["current"])
    assert member_client.delete(f"/api/auth/sessions/{target['id']}").status_code == 200

    remaining = member_client.get("/api/auth/sessions").json()["sessions"]
    assert target["id"] not in {s["id"] for s in remaining}


def test_cannot_revoke_someone_elses_session(client: TestClient, member_client: TestClient) -> None:
    # Sign in as the admin to discover one of THEIR session ids…
    admin_login = client.post(
        "/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert admin_login.status_code == 200
    admin_sessions = client.get("/api/auth/sessions").json()["sessions"]
    assert admin_sessions

    # …then, back as the member, try to revoke it. Sessions are scoped to the
    # owner, so this must 404 rather than touch the admin's session.
    client.post("/api/auth/login", json={"email": MEMBER_EMAIL, "password": MEMBER_PASSWORD})
    admin_session_id = admin_sessions[0]["id"]
    response = client.delete(f"/api/auth/sessions/{admin_session_id}")
    assert response.status_code == 404

    # The admin's session is untouched: signing in as admin still works.
    client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    still_there = client.get("/api/auth/sessions").json()["sessions"]
    assert admin_session_id in {s["id"] for s in still_there}


def test_revoke_others_keeps_the_current_session(admin_client: TestClient) -> None:
    # A second login creates a second session; revoke-others keeps only this one.
    admin_client.post(
        "/api/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    )
    response = admin_client.post("/api/auth/sessions/revoke-others")
    assert response.status_code == 200
    assert response.json()["revoked"] >= 1

    sessions = admin_client.get("/api/auth/sessions").json()["sessions"]
    assert len(sessions) == 1
    assert sessions[0]["current"] is True


def test_change_password_requires_correct_current(client: TestClient, member_client: TestClient) -> None:
    response = member_client.post(
        "/api/auth/change-password",
        json={"currentPassword": "wrong-password", "newPassword": "new-password-1"},
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_change_password_rotates_and_revokes_other_sessions(
    client: TestClient, member_client: TestClient
) -> None:
    # A second login so there is something to revoke.
    member_client.post("/api/auth/login", json={"email": MEMBER_EMAIL, "password": MEMBER_PASSWORD})

    response = member_client.post(
        "/api/auth/change-password",
        json={"currentPassword": MEMBER_PASSWORD, "newPassword": "brand-new-password-1"},
    )
    assert response.status_code == 200, response.text

    # The current session keeps working…
    assert member_client.get("/api/auth/me").status_code == 200
    # …other sessions are gone…
    assert len(member_client.get("/api/auth/sessions").json()["sessions"]) == 1

    # Old password no longer works on a fresh login; new one does.
    member_client.post("/api/auth/logout")
    old = member_client.post(
        "/api/auth/login", json={"email": MEMBER_EMAIL, "password": MEMBER_PASSWORD}
    )
    assert old.status_code == 401
    new = member_client.post(
        "/api/auth/login", json={"email": MEMBER_EMAIL, "password": "brand-new-password-1"}
    )
    assert new.status_code == 200


def test_change_password_enforces_minimum_length(client: TestClient, member_client: TestClient) -> None:
    response = member_client.post(
        "/api/auth/change-password",
        json={"currentPassword": MEMBER_PASSWORD, "newPassword": "short"},
    )
    assert response.status_code == 422
