from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient
from kflow_db import Escalation

MEMBER_EMAIL = "team-member@example.com"
ADMIN2_EMAIL = "team-admin2@example.com"
OWNER_EMAIL = "owner@example.com"
OWNER_PASSWORD = "correct-horse-battery"

SETUP_TOKEN = re.compile(r"token=([\w-]+)")


def invite(client: TestClient, email: str, role: str = "Mentor", tags: list[str] | None = None):
    payload: dict[str, object] = {"email": email, "name": email.split("@", 1)[0].title(), "role": role}
    if tags is not None:
        payload["tags"] = tags
    return client.post("/api/admin/team", json=payload)


def setup_password(client: TestClient, invite_response, password: str) -> None:
    token = SETUP_TOKEN.search(invite_response.json()["setupUrl"]).group(1)
    assert (
        client.post("/api/auth/setup-password", json={"token": token, "password": password}).status_code
        == 200
    )


def member_ids(body: dict) -> dict[str, dict]:
    return {member["email"]: member for member in body["members"]}


@pytest.fixture()
def team_body(admin_client: TestClient) -> dict:
    response = admin_client.get("/api/admin/team")
    assert response.status_code == 200
    return response.json()


@pytest.fixture()
def second_admin(admin_client: TestClient, client: TestClient) -> TestClient:
    """A real (non-owner) admin, invited and signed in on `client`.

    The bootstrapped account is the Owner, so tests that need an *admin's*
    perspective use this session instead."""
    response = invite(admin_client, ADMIN2_EMAIL, role="Admin")
    assert response.status_code == 200, response.text
    setup_password(client, response, "admin2-password-1")
    login = client.post("/api/auth/login", json={"email": ADMIN2_EMAIL, "password": "admin2-password-1"})
    assert login.status_code == 200
    return client


# --- Reading the team -------------------------------------------------------


def test_owner_sees_themselves_as_owner(team_body: dict) -> None:
    members = team_body["members"]
    owners = [m for m in members if m["role"] == "Owner"]
    assert len(owners) == 1
    assert owners[0]["status"] == "active"
    assert owners[0]["isActive"] is True


def test_team_list_includes_workspace_tags(team_body: dict) -> None:
    assert "Refund" in team_body["tags"]


def test_member_can_read_team_but_not_invite(admin_client: TestClient, client: TestClient) -> None:
    response = invite(admin_client, MEMBER_EMAIL)
    assert response.status_code == 200, response.text
    setup_password(client, response, "member-password-1")

    # The invited member reads the team (any signed-in user may view).
    client.post("/api/auth/login", json={"email": MEMBER_EMAIL, "password": "member-password-1"})
    view = client.get("/api/admin/team")
    assert view.status_code == 200
    assert view.json()["viewerRole"] == "Mentor"

    # ...but cannot invite, patch or remove.
    assert invite(client, "nope@example.com").status_code == 403
    target = member_ids(view.json())[MEMBER_EMAIL]["id"]
    assert client.patch(f"/api/admin/team/{target}", json={"role": "Admin"}).status_code == 403
    assert client.delete(f"/api/admin/team/{target}").status_code == 403


# --- Inviting ---------------------------------------------------------------


def test_invite_creates_pending_member_with_email(admin_client: TestClient) -> None:
    response = invite(admin_client, MEMBER_EMAIL, tags=["Refund", " billing "])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["member"]["status"] == "pending"
    assert body["member"]["isActive"] is True  # setup link still works
    assert body["member"]["tags"] == ["Refund", "Billing"]  # canonical vocabulary casing
    assert body["member"]["invitedByName"] is not None
    assert body["member"]["lastLoginAt"] is None
    # Console provider logs the email instead of delivering it.
    assert body["emailSent"] is False
    assert "Logged only" in body["emailDetail"]
    assert SETUP_TOKEN.search(body["setupUrl"]) is not None


def test_invite_rejects_unknown_tags(admin_client: TestClient) -> None:
    response = invite(admin_client, MEMBER_EMAIL, tags=["Refund", "Not a real tag"])
    assert response.status_code == 400
    assert "Not a real tag" in response.json()["error"]["message"]


def test_invite_sets_initial_availability_and_capacity(admin_client: TestClient) -> None:
    response = admin_client.post(
        "/api/admin/team",
        json={
            "email": MEMBER_EMAIL,
            "name": "Invite Agent",
            "role": "Agent",
            "tags": ["Refund"],
            "available": False,
            "capacity": 3,
        },
    )
    assert response.status_code == 200, response.text
    member = response.json()["member"]
    assert member["role"] == "Agent"
    assert member["available"] is False
    assert member["capacity"] == 3


def test_agent_role_is_assignable_without_admin_powers(
    admin_client: TestClient, client: TestClient
) -> None:
    response = invite(admin_client, MEMBER_EMAIL, role="Agent")
    assert response.status_code == 200, response.text
    assert response.json()["member"]["role"] == "Agent"
    setup_password(client, response, "member-password-1")
    client.post("/api/auth/login", json={"email": MEMBER_EMAIL, "password": "member-password-1"})
    assert invite(client, "other@example.com").status_code == 403


def test_invite_rejects_owner_role(admin_client: TestClient) -> None:
    assert invite(admin_client, MEMBER_EMAIL, role="Owner").status_code == 400


def test_duplicate_invite_conflicts(admin_client: TestClient) -> None:
    assert invite(admin_client, MEMBER_EMAIL).status_code == 200
    assert invite(admin_client, MEMBER_EMAIL).status_code == 409


def test_setup_password_activates_the_member(admin_client: TestClient, client: TestClient) -> None:
    setup_password(client, invite(admin_client, MEMBER_EMAIL), "member-password-1")
    members = member_ids(admin_client.get("/api/admin/team").json())
    assert members[MEMBER_EMAIL]["status"] == "active"


# --- Patching ---------------------------------------------------------------


@pytest.fixture()
def active_member(admin_client: TestClient, client: TestClient) -> str:
    response = invite(admin_client, MEMBER_EMAIL, tags=["Refund"])
    setup_password(client, response, "member-password-1")
    return member_ids(admin_client.get("/api/admin/team").json())[MEMBER_EMAIL]["id"]


def test_admin_can_change_role_tags_and_capacity(admin_client: TestClient, active_member: str) -> None:
    response = admin_client.patch(
        f"/api/admin/team/{active_member}",
        json={"name": "Renamed Member", "role": "Mentor", "tags": ["Billing"]},
    )
    assert response.status_code == 200, response.text
    member = response.json()["member"]
    assert member["name"] == "Renamed Member"
    assert member["role"] == "Mentor"
    assert member["tags"] == ["Billing"]


def test_admin_cannot_touch_the_owner(
    admin_client: TestClient, second_admin: TestClient, team_body: dict
) -> None:
    owner_id = next(m["id"] for m in team_body["members"] if m["role"] == "Owner")
    for payload in ({"role": "Mentor"}, {"status": "disabled"}, {"tags": []}):
        assert second_admin.patch(f"/api/admin/team/{owner_id}", json=payload).status_code == 403
    assert second_admin.delete(f"/api/admin/team/{owner_id}").status_code == 403

    # A plain admin still manages everyone else — the block is owner-specific.
    response = invite(admin_client, MEMBER_EMAIL)
    member_id = response.json()["member"]["id"]
    assert second_admin.patch(f"/api/admin/team/{member_id}", json={"tags": ["Refund"]}).status_code == 200


def test_admin_cannot_change_own_role(second_admin: TestClient) -> None:
    me = second_admin.get("/api/auth/me").json()["user"]
    response = second_admin.patch(f"/api/admin/team/{me['id']}", json={"role": "Mentor"})
    assert response.status_code == 403
    # Tags still work.
    ok = second_admin.patch(f"/api/admin/team/{me['id']}", json={"tags": ["Refund"]})
    assert ok.status_code == 200


def test_admin_cannot_disable_own_account(second_admin: TestClient) -> None:
    me = second_admin.get("/api/auth/me").json()["user"]
    assert second_admin.patch(f"/api/admin/team/{me['id']}", json={"status": "disabled"}).status_code == 400


def test_owner_cannot_be_removed_even_by_themselves(admin_client: TestClient) -> None:
    me = admin_client.get("/api/auth/me").json()["user"]
    response = admin_client.delete(f"/api/admin/team/{me['id']}")
    assert response.status_code == 403
    assert "owner" in response.json()["error"]["message"].lower()


def test_admin_cannot_remove_own_account(second_admin: TestClient) -> None:
    me = second_admin.get("/api/auth/me").json()["user"]
    assert second_admin.delete(f"/api/admin/team/{me['id']}").status_code == 400


def test_disabling_kills_sessions(admin_client: TestClient, client: TestClient, active_member: str) -> None:
    assert client_login_works(client, MEMBER_EMAIL)

    response = admin_client.patch(f"/api/admin/team/{active_member}", json={"status": "disabled"})
    assert response.status_code == 200
    assert response.json()["member"]["status"] == "disabled"
    assert response.json()["member"]["isActive"] is False
    assert not client_login_works(client, MEMBER_EMAIL)

    # Re-enabling lets them back in.
    admin_client.patch(f"/api/admin/team/{active_member}", json={"status": "active"})
    assert client_login_works(client, MEMBER_EMAIL)


def test_pending_member_cannot_be_activated_without_setup(admin_client: TestClient) -> None:
    response = invite(admin_client, MEMBER_EMAIL)
    member_id = response.json()["member"]["id"]
    patch = admin_client.patch(f"/api/admin/team/{member_id}", json={"status": "active"})
    assert patch.status_code == 400
    assert "resend the invite" in patch.json()["error"]["message"]


# --- Availability (self-service) -------------------------------------------


def test_member_can_mark_themselves_away(
    admin_client: TestClient, client: TestClient, active_member: str
) -> None:
    assert client.post(
        "/api/auth/login", json={"email": MEMBER_EMAIL, "password": "member-password-1"}
    ).status_code == 200

    patched = client.patch(f"/api/admin/team/{active_member}", json={"available": False})
    assert patched.status_code == 200, patched.text
    assert patched.json()["member"]["available"] is False

    # Every other field stays admin-only.
    assert client.patch(f"/api/admin/team/{active_member}", json={"name": "Renamed"}).status_code == 403
    assert client.patch(f"/api/admin/team/{active_member}", json={"capacity": 4}).status_code == 403

    # And they cannot mark anyone else away.
    owner_id = next(m["id"] for m in client.get("/api/admin/team").json()["members"] if m["role"] == "Owner")
    assert client.patch(f"/api/admin/team/{owner_id}", json={"available": False}).status_code == 403


def test_availability_change_is_logged_without_coalescing(
    admin_client: TestClient, client: TestClient, active_member: str
) -> None:
    client.post("/api/auth/login", json={"email": MEMBER_EMAIL, "password": "member-password-1"})
    assert client.patch(f"/api/admin/team/{active_member}", json={"available": False}).status_code == 200
    assert client.patch(f"/api/admin/team/{active_member}", json={"available": True}).status_code == 200

    # The admin client shares the cookie jar, so sign back in as the admin
    # before reading the admin-only activity feed.
    admin_client.post("/api/auth/login", json={"email": OWNER_EMAIL, "password": OWNER_PASSWORD})
    feed = admin_client.get("/api/admin/activity", params={"type": "team.availability_changed"})
    assert feed.status_code == 200
    events = feed.json()["events"]
    assert len(events) == 2  # two transitions, not one compressed row
    assert [event["meta"]["available"] for event in events] == [True, False]


# --- Load -------------------------------------------------------------------


def test_team_list_reports_open_assignment_load(admin_client: TestClient, team_body: dict) -> None:
    owner_id = next(m["id"] for m in team_body["members"] if m["role"] == "Owner")
    assert team_body["members"][0]["openAssignments"] == 0

    with admin_client.app.state.session_factory() as db:
        for key, status in (("load-assigned", "assigned"), ("load-picked-up", "picked_up")):
            db.add(Escalation(
                idempotency_key=key, phone="+919876543210", summary="Load test",
                status=status, assigned_user_id=owner_id,
            ))
        db.add(Escalation(
            idempotency_key="load-unassigned", phone="+919876543210", summary="Load test",
            status="unassigned",
        ))
        db.commit()

    member = next(m for m in admin_client.get("/api/admin/team").json()["members"] if m["id"] == owner_id)
    assert member["openAssignments"] == 2  # claimed work still counts as load


# --- Removing ---------------------------------------------------------------


def test_admin_can_remove_a_member(admin_client: TestClient, client: TestClient, active_member: str) -> None:
    response = admin_client.delete(f"/api/admin/team/{active_member}")
    assert response.status_code == 200
    assert response.json()["removedEmail"] == MEMBER_EMAIL
    emails = [m["email"] for m in admin_client.get("/api/admin/team").json()["members"]]
    assert MEMBER_EMAIL not in emails
    setup_password(client, invite(admin_client, MEMBER_EMAIL), "member-password-2")  # email freed


def test_unknown_member_is_404(admin_client: TestClient) -> None:
    assert admin_client.patch("/api/admin/team/nope", json={"tags": ["Refund"]}).status_code == 404
    assert admin_client.delete("/api/admin/team/nope").status_code == 404
    assert admin_client.post("/api/admin/team/nope/resend-invite").status_code == 404


# --- Resending --------------------------------------------------------------


def test_resend_invite_invalidates_the_old_token(
    admin_client: TestClient, client: TestClient
) -> None:
    first = invite(admin_client, MEMBER_EMAIL)
    old_token = SETUP_TOKEN.search(first.json()["setupUrl"]).group(1)

    resend = admin_client.post(f"/api/admin/team/{first.json()['member']['id']}/resend-invite")
    assert resend.status_code == 200, resend.text
    new_token = SETUP_TOKEN.search(resend.json()["setupUrl"]).group(1)

    # The old token was consumed by the resend; the new one activates.
    used = client.post(
        "/api/auth/setup-password", json={"token": old_token, "password": "member-password-1"}
    )
    assert used.status_code == 400
    assert (
        client.post(
            "/api/auth/setup-password", json={"token": new_token, "password": "member-password-1"}
        ).status_code
        == 200
    )


def test_resend_rejects_active_members(admin_client: TestClient, active_member: str) -> None:
    response = admin_client.post(f"/api/admin/team/{active_member}/resend-invite")
    assert response.status_code == 400
    assert "already has a password" in response.json()["error"]["message"]


def test_resend_rejects_disabled_pending_members(admin_client: TestClient) -> None:
    response = invite(admin_client, MEMBER_EMAIL)
    member_id = response.json()["member"]["id"]
    admin_client.patch(f"/api/admin/team/{member_id}", json={"status": "disabled"})
    resend = admin_client.post(f"/api/admin/team/{member_id}/resend-invite")
    assert resend.status_code == 400
    assert "disabled" in resend.json()["error"]["message"]


# --- Tag cascade from workspace vocabulary ----------------------------------


def test_removing_a_workspace_tag_cascades_to_members(
    admin_client: TestClient, client: TestClient
) -> None:
    setup_password(client, invite(admin_client, MEMBER_EMAIL, tags=["Refund"]), "member-password-1")
    member = member_ids(admin_client.get("/api/admin/team").json())[MEMBER_EMAIL]
    assert member["tags"] == ["Refund"]

    # Remove "Refund" from the vocabulary via the settings PATCH.
    tags = admin_client.get("/api/admin/settings").json()["settings"]["tags"]
    remaining = [t for t in tags if t != "Refund"]
    assert admin_client.patch("/api/admin/settings", json={"tags": remaining}).status_code == 200

    member = member_ids(admin_client.get("/api/admin/team").json())[MEMBER_EMAIL]
    assert member["tags"] == []


# --- helpers ----------------------------------------------------------------


def client_login_works(client: TestClient, email: str, password: str = "member-password-1") -> bool:
    """Login as `email` through a fresh client — the fixture's cookie jar is
    the admin's, and sessions must not leak between the two."""
    response = TestClient(client.app).post(
        "/api/auth/login", json={"email": email, "password": password}
    )
    return response.status_code == 200
