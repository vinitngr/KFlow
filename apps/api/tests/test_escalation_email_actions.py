from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient
from kflow_email import SendResult
from sqlalchemy import select

from kflow_api.config import Settings
from kflow_api.services.api_keys import generate_api_key
from kflow_api.services.escalation_links import (
    ACTION_OPEN,
    ACTION_RESOLVE,
    EmailLinkConfigError,
    escalation_action_urls,
    sign_escalation_action,
    verify_escalation_action,
)
from kflow_api.services.escalations import chat_url
from kflow_api.services.settings import get_workspace_settings
from kflow_db import Escalation, MemberNotification, TeamProfile

MEMBER_EMAIL = "email-actions-member@example.com"
MEMBER2_EMAIL = "email-actions-member2@example.com"
ADMIN2_EMAIL = "email-actions-admin2@example.com"
MEMBER_PASSWORD = "member-password-1"
SETUP_TOKEN = re.compile(r"token=([\w-]+)")
TOKEN_IN_URL = re.compile(r"/api/email-actions/escalations/([A-Za-z0-9_.-]+)")


def tool_headers(client: TestClient) -> dict[str, str]:
    with client.app.state.session_factory() as db:
        _, raw = generate_api_key(db, name="Kipps agent", created_by=None)
    return {"Authorization": f"Bearer {raw}"}


def invite_user(
    admin_client: TestClient, client: TestClient, email: str, *, role: str = "Mentor", tags: list[str] | None = None
) -> dict:
    payload: dict[str, object] = {
        "email": email,
        "name": email.split("@", 1)[0].title(),
        "role": role,
        "tags": tags or [],
    }
    invited = admin_client.post("/api/admin/team", json=payload)
    assert invited.status_code == 200, invited.text
    token = SETUP_TOKEN.search(invited.json()["setupUrl"]).group(1)
    setup_client = TestClient(client.app)
    setup = setup_client.post(
        "/api/auth/setup-password", json={"token": token, "password": MEMBER_PASSWORD}
    )
    assert setup.status_code == 200, setup.text
    return invited.json()["member"]


def create_member(
    admin_client: TestClient, client: TestClient, email: str = MEMBER_EMAIL, *, capacity: int = 0
) -> dict:
    member = invite_user(admin_client, client, email, tags=["Refund"])
    patch = admin_client.patch(
        f"/api/admin/team/{member['id']}", json={"capacity": capacity, "available": True}
    )
    assert patch.status_code == 200, patch.text
    return patch.json()["member"]


def login_client(client: TestClient, email: str) -> TestClient:
    second = TestClient(client.app)
    login = second.post("/api/auth/login", json={"email": email, "password": MEMBER_PASSWORD})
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


def relative_path(config: Settings, url: str) -> str:
    return url.removeprefix(config.api_public_url.rstrip("/"))


def test_claim_and_resolve_email_links_update_state_and_inbox(
    admin_client: TestClient, client: TestClient
) -> None:
    member = create_member(admin_client, client)
    headers = tool_headers(client)
    assert escalate(client, headers, "esc-link-1", "+919876543220").status_code == 200
    esc = escalation_by_key(client, "esc-link-1")
    assert esc.assigned_user_id == member["id"]

    config = client.app.state.settings
    open_url, resolve_url = escalation_action_urls(
        config, escalation_id=esc.id, user_id=member["id"]
    )

    claimed = client.get(relative_path(config, open_url), follow_redirects=False)
    assert claimed.status_code == 302
    assert claimed.headers["location"] == chat_url(config, "+919876543220")
    assert claimed.headers["cache-control"] == "no-store"

    with client.app.state.session_factory() as db:
        row = db.get(Escalation, esc.id)
        assert row.status == "picked_up" and row.picked_up_at is not None

    member_app = login_client(client, MEMBER_EMAIL)
    note = next(
        n for n in member_app.get("/api/admin/notifications").json()["notifications"]
        if n["subjectId"] == esc.id
    )
    assert note["readAt"] is not None
    assert note["escalationStatus"] == "picked_up"

    done = client.get(relative_path(config, resolve_url), follow_redirects=False)
    assert done.status_code == 200
    assert done.headers["content-type"].startswith("text/html")
    assert "resolved" in done.text.lower()

    with client.app.state.session_factory() as db:
        row = db.get(Escalation, esc.id)
        assert row.status == "resolved" and row.resolved_at is not None
        assert db.get(TeamProfile, member["id"]).handled_total == 1
        unread = db.scalar(
            select(MemberNotification).where(
                MemberNotification.user_id == member["id"],
                MemberNotification.subject_id == esc.id,
                MemberNotification.read_at.is_(None),
            )
        )
        assert unread is None

    # Idempotent second click still shows the confirmation page.
    again = client.get(relative_path(config, resolve_url), follow_redirects=False)
    assert again.status_code == 200


def test_email_link_rejects_tampering_expiry_and_other_members(
    admin_client: TestClient, client: TestClient
) -> None:
    member = create_member(admin_client, client)
    headers = tool_headers(client)
    assert escalate(client, headers, "esc-link-bad", "+919876543221").status_code == 200
    esc = escalation_by_key(client, "esc-link-bad")
    assert esc.assigned_user_id == member["id"]
    other = create_member(admin_client, client, MEMBER2_EMAIL)
    config = client.app.state.settings

    good_open, _ = escalation_action_urls(config, escalation_id=esc.id, user_id=member["id"])
    # Flip a character in the middle of the signature, not the final base64url
    # character: the trailing character can differ only in ignored padding bits
    # and still decode to the exact same signature bytes.
    signature_start = good_open.rfind(".") + 1
    tamper_at = signature_start + 10
    replacement = "A" if good_open[tamper_at] != "A" else "B"
    tampered = good_open[:tamper_at] + replacement + good_open[tamper_at + 1 :]
    bad = client.get(relative_path(config, tampered), follow_redirects=False)
    assert bad.status_code == 400
    assert bad.headers["content-type"].startswith("text/html")

    expired_token = sign_escalation_action(
        config, escalation_id=esc.id, user_id=member["id"], action=ACTION_OPEN, ttl_hours=-1
    )
    expired = client.get(
        f"/api/email-actions/escalations/{expired_token}", follow_redirects=False
    )
    assert expired.status_code == 400

    # A recipient who does not own the assigned escalation cannot claim or
    # resolve it with a link signed for them.
    stolen_open, stolen_resolve = escalation_action_urls(
        config, escalation_id=esc.id, user_id=other["id"]
    )
    assert client.get(relative_path(config, stolen_open), follow_redirects=False).status_code == 403
    assert client.get(relative_path(config, stolen_resolve), follow_redirects=False).status_code == 403

    with client.app.state.session_factory() as db:
        row = db.get(Escalation, esc.id)
        assert row.status == "assigned" and row.assigned_user_id == member["id"]


def test_signing_requires_secret_in_production() -> None:
    production = Settings(env="production", email_link_secret="")
    with pytest.raises(EmailLinkConfigError):
        sign_escalation_action(
            production, escalation_id="e1", user_id="u1", action=ACTION_RESOLVE
        )


def test_escalation_email_sends_one_message_per_recipient_with_own_links(
    admin_client: TestClient, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    invite_user(admin_client, client, ADMIN2_EMAIL, role="Admin")

    class FakeSender:
        def __init__(self) -> None:
            self.messages = []

        async def send(self, message):
            self.messages.append(message)
            return SendResult(provider="fake", delivered=True)

    sender = FakeSender()

    def fake_build_sender(db, config):
        return sender, get_workspace_settings(db, config)

    monkeypatch.setattr("kflow_api.services.escalations.build_sender", fake_build_sender)

    headers = tool_headers(client)
    assert escalate(client, headers, "esc-link-mail", "+919876543222").status_code == 200
    esc = escalation_by_key(client, "esc-link-mail")
    assert esc.status == "unassigned" and esc.email_status == "sent"

    config = client.app.state.settings
    members = {
        m["email"]: m
        for m in admin_client.get("/api/admin/team").json()["members"]
    }
    expected_emails = {"owner@example.com", ADMIN2_EMAIL}
    assert len(sender.messages) == 2
    assert {message.to[0] for message in sender.messages} == expected_emails
    assert all(len(message.to) == 1 for message in sender.messages)
    assert all(message.html for message in sender.messages)

    seen = set()
    for message in sender.messages:
        tokens = TOKEN_IN_URL.findall(message.text)
        assert len(tokens) == 2
        assert TOKEN_IN_URL.findall(message.html or "") == tokens
        recipient = members[message.to[0]]
        for token in tokens:
            action = verify_escalation_action(config, token)
            assert action.escalation_id == esc.id
            assert action.user_id == recipient["id"]
            seen.add(action.action)
    assert seen == {ACTION_OPEN, ACTION_RESOLVE}
