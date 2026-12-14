from __future__ import annotations

from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD


def _token_from(url: str) -> str:
    parsed = urlparse(url)
    token = parse_qs(parsed.query).get("token", [""])[0]
    assert token, f"no token in {url}"
    return token


def test_admin_can_invite_and_invitee_can_set_password(admin_client: TestClient) -> None:
    invite = admin_client.post(
        "/api/admin/team",
        json={"email": "teammate@example.com", "name": "Team Mate", "role": "Member"},
    )
    assert invite.status_code == 200, invite.text
    body = invite.json()
    assert body["ok"] is True
    assert body["setupUrl"]

    token = _token_from(body["setupUrl"])
    setup = admin_client.post(
        "/api/auth/setup-password",
        json={"token": token, "password": "a-new-password-1"},
    )
    assert setup.status_code == 200, setup.text

    replay = admin_client.post(
        "/api/auth/setup-password",
        json={"token": token, "password": "another-password"},
    )
    assert replay.status_code == 400

    login = admin_client.post(
        "/api/auth/login",
        json={"email": "teammate@example.com", "password": "a-new-password-1"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "Member"


def test_invited_member_cannot_invite(admin_client: TestClient) -> None:
    invite = admin_client.post(
        "/api/admin/team",
        json={"email": "member@example.com", "name": "Member Person", "role": "Member"},
    )
    assert invite.status_code == 200
    token = _token_from(invite.json()["setupUrl"])
    assert (
        admin_client.post(
            "/api/auth/setup-password",
            json={"token": token, "password": "member-password-1"},
        ).status_code
        == 200
    )
    assert (
        admin_client.post(
            "/api/auth/login",
            json={"email": "member@example.com", "password": "member-password-1"},
        ).status_code
        == 200
    )

    forbidden = admin_client.post(
        "/api/admin/team",
        json={"email": "someone@example.com", "name": "Someone", "role": "Member"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "FORBIDDEN"


def test_duplicate_invite_conflicts(admin_client: TestClient) -> None:
    payload = {"email": "dup@example.com", "name": "Dup", "role": "Member"}
    assert admin_client.post("/api/admin/team", json=payload).status_code == 200
    again = admin_client.post("/api/admin/team", json=payload)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "CONFLICT"


def test_forgot_password_issues_single_use_reset(admin_client: TestClient) -> None:
    first = admin_client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert first.status_code == 200
    old_cookie = admin_client.cookies.get("kflow_session")

    forgot = admin_client.post("/api/auth/forgot-password", json={"email": ADMIN_EMAIL})
    assert forgot.status_code == 200
    reset_url = forgot.json()["resetUrl"]
    assert reset_url
    token = _token_from(reset_url)

    reset = admin_client.post(
        "/api/auth/reset-password",
        json={"token": token, "password": "brand-new-password-1"},
    )
    assert reset.status_code == 200, reset.text

    replay = admin_client.post(
        "/api/auth/reset-password",
        json={"token": token, "password": "yet-another-password"},
    )
    assert replay.status_code == 400

    # The reset revokes existing sessions.
    admin_client.cookies.set("kflow_session", old_cookie or "")
    assert admin_client.get("/api/auth/me").status_code == 401

    assert (
        admin_client.post(
            "/api/auth/login",
            json={"email": ADMIN_EMAIL, "password": "brand-new-password-1"},
        ).status_code
        == 200
    )


def test_forgot_password_does_not_reveal_unknown_email(client: TestClient) -> None:
    response = client.post(
        "/api/auth/forgot-password",
        json={"email": "nobody@example.com"},
    )
    assert response.status_code == 200
    assert response.json()["resetUrl"] is None
