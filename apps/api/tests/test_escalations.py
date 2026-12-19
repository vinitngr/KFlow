from __future__ import annotations

import re

from fastapi.testclient import TestClient
from sqlalchemy import select

from kflow_db import Escalation, MemberNotification, TeamProfile
from kflow_api.services.api_keys import generate_api_key

MEMBER_EMAIL = "esc-member@example.com"
MEMBER_PASSWORD = "member-password-1"
OWNER_EMAIL = "owner@example.com"
OWNER_PASSWORD = "correct-horse-battery"
SETUP_TOKEN = re.compile(r"token=([\w-]+)")


def tool_headers(client: TestClient) -> dict[str, str]:
    with client.app.state.session_factory() as db:
        _, raw = generate_api_key(db, name="Kipps agent", created_by=None)
    return {"Authorization": f"Bearer {raw}"}


def add_member(
    admin_client: TestClient, client: TestClient, *, capacity: int = 0, available: bool = True
) -> dict:
    invited = admin_client.post(
        "/api/admin/team",
        json={"email": MEMBER_EMAIL, "name": "Esc Member", "role": "Mentor", "tags": ["Refund"]},
    )
    assert invited.status_code == 200, invited.text
    token = SETUP_TOKEN.search(invited.json()["setupUrl"]).group(1)
    setup = client.post(
        "/api/auth/setup-password", json={"token": token, "password": MEMBER_PASSWORD}
    )
    assert setup.status_code == 200, setup.text
    member = invited.json()["member"]
    patch = admin_client.patch(
        f"/api/admin/team/{member['id']}", json={"capacity": capacity, "available": available}
    )
    assert patch.status_code == 200, patch.text
    return patch.json()["member"]


def member_client(client: TestClient) -> TestClient:
    """A separate cookie jar so the admin session on `client` stays put."""
    second = TestClient(client.app)
    login = second.post("/api/auth/login", json={"email": MEMBER_EMAIL, "password": MEMBER_PASSWORD})
    assert login.status_code == 200, login.text
    return second


def escalate(client: TestClient, headers: dict[str, str], key: str, phone: str):
    return client.post(
        "/api/tools/escalate_conversation",
        headers=headers,
        json={
            "phone": phone,
            "summary": "Learner wants a refund for a missing module.",
            "tags": ["Refund"],
            "priority": "high",
            "learnerName": "Rohan",
            "idempotencyKey": key,
        },
    )


def escalation_by_key(client: TestClient, key: str) -> Escalation:
    with client.app.state.session_factory() as db:
        row = db.scalar(select(Escalation).where(Escalation.idempotency_key == key))
        assert row is not None
        return row


def open_load(client: TestClient, email: str) -> int:
    members = client.get("/api/admin/team").json()["members"]
    return next(m["openAssignments"] for m in members if m["email"] == email)


def test_capacity_skips_member_falls_back_to_admins_and_releases_on_resolve(
    admin_client: TestClient, client: TestClient
) -> None:
    member = add_member(admin_client, client, capacity=1)
    headers = tool_headers(client)

    first = escalate(client, headers, "esc-load-1", "+919876543210")
    assert first.status_code == 200, first.text
    esc1 = escalation_by_key(client, "esc-load-1")
    assert esc1.status == "assigned" and esc1.assigned_user_id == member["id"]
    assert open_load(client, MEMBER_EMAIL) == 1

    # At capacity: the member is skipped, but the escalation is still
    # recorded unassigned and active admins are alerted (even untagged ones).
    second = escalate(client, headers, "esc-load-2", "+919876543211")
    assert second.status_code == 200, second.text
    esc2 = escalation_by_key(client, "esc-load-2")
    assert esc2.status == "unassigned" and esc2.assigned_user_id is None

    inbox = admin_client.get("/api/admin/notifications").json()["notifications"]
    fallback_note = next(n for n in inbox if n["subjectId"] == esc2.id)
    assert fallback_note["escalationStatus"] == "unassigned"
    assert fallback_note["canResolve"] is True

    # The member sees their assigned chat, picks it up (load unchanged), then
    # resolves it — only resolution frees capacity.
    member_app = member_client(client)
    own_note = next(
        n for n in member_app.get("/api/admin/notifications").json()["notifications"]
        if n["subjectId"] == esc1.id
    )
    assert own_note["escalationStatus"] == "assigned" and own_note["canResolve"] is True
    assert member_app.post(f"/api/admin/escalations/{esc1.id}/pickup").status_code == 200
    assert open_load(admin_client, MEMBER_EMAIL) == 1
    assert member_app.post(f"/api/admin/escalations/{esc1.id}/resolve").status_code == 200
    assert open_load(admin_client, MEMBER_EMAIL) == 0
    with client.app.state.session_factory() as db:
        assert db.get(TeamProfile, member["id"]).handled_total == 1

    third = escalate(client, headers, "esc-load-3", "+919876543212")
    assert third.status_code == 200, third.text
    assert escalation_by_key(client, "esc-load-3").assigned_user_id == member["id"]


def test_away_member_is_skipped_and_resolve_is_owner_or_admin_only(
    admin_client: TestClient, client: TestClient
) -> None:
    member = add_member(admin_client, client)
    member_app = member_client(client)
    away = member_app.patch(f"/api/admin/team/{member['id']}", json={"available": False})
    assert away.status_code == 200

    headers = tool_headers(client)
    assert escalate(client, headers, "esc-away-1", "+919876543213").status_code == 200
    esc = escalation_by_key(client, "esc-away-1")
    assert esc.status == "unassigned" and esc.assigned_user_id is None

    # A plain member cannot pick up or resolve an unassigned escalation.
    assert member_app.post(f"/api/admin/escalations/{esc.id}/pickup").status_code == 403
    assert member_app.post(f"/api/admin/escalations/{esc.id}/resolve").status_code == 403

    # The owner picks up the fallback and resolves it.
    assert admin_client.post(f"/api/admin/escalations/{esc.id}/pickup").status_code == 200
    # Now it belongs to the owner; the member still cannot resolve it.
    assert member_app.post(f"/api/admin/escalations/{esc.id}/resolve").status_code == 403
    done = admin_client.post(f"/api/admin/escalations/{esc.id}/resolve")
    assert done.status_code == 200 and done.json()["status"] == "resolved"
    # Idempotent retry.
    assert admin_client.post(f"/api/admin/escalations/{esc.id}/resolve").status_code == 200

    with client.app.state.session_factory() as db:
        row = db.get(Escalation, esc.id)
        assert row.status == "resolved" and row.resolved_at is not None

    # The resolved state is visible to recipients through the inbox payload.
    admin_note = next(
        n for n in admin_client.get("/api/admin/notifications").json()["notifications"]
        if n["subjectId"] == esc.id
    )
    assert admin_note["escalationStatus"] == "resolved"
    assert admin_note["canResolve"] is False


def test_resolving_marks_notification_read_in_ui_payload(
    admin_client: TestClient, client: TestClient
) -> None:
    add_member(admin_client, client)
    headers = tool_headers(client)
    assert escalate(client, headers, "esc-read-1", "+919876543214").status_code == 200
    esc = escalation_by_key(client, "esc-read-1")
    member_app = member_client(client)
    note = next(
        n for n in member_app.get("/api/admin/notifications").json()["notifications"]
        if n["subjectId"] == esc.id
    )
    read = member_app.post(f"/api/admin/notifications/{note['id']}/read")
    assert read.status_code == 200
    payload = read.json()["notification"]
    assert payload["readAt"] is not None
    assert payload["escalationStatus"] == "assigned"
    assert payload["canResolve"] is True
    with client.app.state.session_factory() as db:
        assert db.get(MemberNotification, note["id"]) is not None
