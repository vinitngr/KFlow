from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD
ADMIN_PASSWORD = "correct-horse-battery"

MEMBER_EMAIL = "settings-member@example.com"
MEMBER_PASSWORD = "member-password-1"


@pytest.fixture()
def member_client(admin_client: TestClient) -> TestClient:
    """A signed-in non-admin, created through the real invite flow."""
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
    # The setup response also revoked other sessions; sign in as the member.
    assert admin_client.post("/api/auth/logout").status_code == 200
    assert (
        admin_client.post(
            "/api/auth/login", json={"email": MEMBER_EMAIL, "password": MEMBER_PASSWORD}
        ).status_code
        == 200
    )
    return admin_client


# --- GET settings ----------------------------------------------------------


def test_settings_require_a_session(client: TestClient) -> None:
    assert client.get("/api/admin/settings").status_code == 401


def test_admin_can_read_settings(admin_client: TestClient) -> None:
    body = admin_client.get("/api/admin/settings").json()
    assert body["ok"] is True
    assert body["settings"]["workspaceName"]
    assert body["settings"]["email"]["provider"] == "console"
    assert body["settings"]["escalation"]["rules"]
    assert body["settings"]["refundPolicy"]["autoThreshold"] == 85
    assert body["server"]["webhookUrl"].endswith("/api/kipps/events")
    assert body["server"]["brevoConfigured"] is False
    assert "console" in body["server"]["availableEmailProviders"]


def test_member_can_read_but_not_write(client: TestClient, member_client: TestClient) -> None:
    assert member_client.get("/api/admin/settings").status_code == 200
    response = member_client.patch(
        "/api/admin/settings", json={"workspaceName": "Nope"}
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


# --- PATCH settings --------------------------------------------------------


def test_admin_can_patch_general_section(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={"workspaceName": "  Kipps Learning  ", "supportEmail": "help@example.com"},
    )
    assert response.status_code == 200, response.text
    settings = response.json()["settings"]
    assert settings["workspaceName"] == "Kipps Learning"
    assert settings["supportEmail"] == "help@example.com"
    assert response.json()["updatedByName"] == "Admin"

    # Narrow patch: unrelated sections survive.
    after = admin_client.get("/api/admin/settings").json()["settings"]
    assert after["escalation"]["reroute"] is True


def test_patch_ignores_untouched_optional_fields(admin_client: TestClient) -> None:
    # Seed a support email, then patch something unrelated: the untouched
    # field must survive verbatim (partial patch, no implicit clears).
    admin_client.patch("/api/admin/settings", json={"supportEmail": "help@example.com"})
    response = admin_client.patch(
        "/api/admin/settings",
        json={"workspaceName": "Kipps.ai"},
    )
    assert response.status_code == 200
    assert response.json()["settings"]["supportEmail"] == "help@example.com"


# --- Tags (workspace vocabulary) -------------------------------------------


def test_settings_include_default_tags(admin_client: TestClient) -> None:
    tags = admin_client.get("/api/admin/settings").json()["settings"]["tags"]
    assert "Refund" in tags and "Billing" in tags
    assert len(tags) >= 5


def test_patch_tags_adds_and_dedupes(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={"tags": ["Refund", "Partnerships", "  Refund  "]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["settings"]["tags"] == ["Refund", "Partnerships"]


def test_patch_tags_cascades_escalation_rules(admin_client: TestClient) -> None:
    response = admin_client.patch("/api/admin/settings", json={"tags": ["Billing"]})
    assert response.status_code == 200
    settings = response.json()["settings"]
    assert settings["tags"] == ["Billing"]
    assert [rule["tag"] for rule in settings["escalation"]["rules"]] == ["Billing"]


def test_patch_rejects_empty_tag_list(admin_client: TestClient) -> None:
    response = admin_client.patch("/api/admin/settings", json={"tags": ["   "]})
    assert response.status_code == 400


def test_escalation_rules_must_reference_known_tags(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={
            "escalation": {
                "reroute": True,
                "welcome": True,
                "rules": [{"tag": "Not-a-tag", "sla": 10}],
            }
        },
    )
    assert response.status_code == 400
    assert "Not-a-tag" in response.json()["error"]["message"]


def test_tag_and_its_rule_can_be_added_in_one_patch(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={
            "tags": ["Refund", "Partnerships"],
            "escalation": {
                "reroute": True,
                "welcome": True,
                "rules": [{"tag": "Partnerships", "sla": 45}],
            },
        },
    )
    assert response.status_code == 200, response.text
    settings = response.json()["settings"]
    assert settings["tags"] == ["Refund", "Partnerships"]
    assert [rule["tag"] for rule in settings["escalation"]["rules"]] == ["Partnerships"]


def test_patch_validates_workspace_name(admin_client: TestClient) -> None:
    assert admin_client.patch("/api/admin/settings", json={"workspaceName": ""}).status_code == 422
    too_long = admin_client.patch("/api/admin/settings", json={"workspaceName": "x" * 121})
    assert too_long.status_code == 422


def test_patch_rejects_unconfigured_email_provider(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={"email": {"provider": "brevo", "fromName": "Kipps", "fromAddress": "from@example.com"}},
    )
    assert response.status_code == 400
    assert "not configured" in response.json()["error"]["message"]


def test_patch_accepts_configured_email_provider(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={"email": {"provider": "console", "fromName": "Kipps Support", "fromAddress": "from@example.com"}},
    )
    assert response.status_code == 200
    assert response.json()["settings"]["email"]["provider"] == "console"


def test_patch_escalation_rules(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={
            "tags": ["Refund", "Partnerships"],
            "escalation": {
                "reroute": False,
                "welcome": True,
                "rules": [{"tag": "Refund", "sla": 30}, {"tag": "Partnerships", "sla": 45}],
            },
        },
    )
    assert response.status_code == 200, response.text
    escalation = response.json()["settings"]["escalation"]
    assert escalation["reroute"] is False
    assert [rule["tag"] for rule in escalation["rules"]] == ["Refund", "Partnerships"]


def test_patch_rejects_duplicate_escalation_tags(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={
            "escalation": {
                "reroute": True,
                "welcome": True,
                "rules": [{"tag": "Refund", "sla": 10}, {"tag": "Refund", "sla": 20}],
            }
        },
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_patch_validates_rule_bounds(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={
            "escalation": {
                "reroute": True,
                "welcome": True,
                "rules": [{"tag": "Refund", "sla": 0}],
            }
        },
    )
    assert response.status_code == 422


def test_patch_refund_policy(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={"refundPolicy": {"autoThreshold": 90, "highValue": 25000, "windowDays": 14, "progressLimit": 40}},
    )
    assert response.status_code == 200
    assert response.json()["settings"]["refundPolicy"] == {
        "autoThreshold": 90,
        "highValue": 25000,
        "windowDays": 14,
        "progressLimit": 40,
        "processingDays": 5,
        "allowPartialRefunds": False,
        "requireProof": True,
    }


def test_patch_new_policy_sections(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={
            "enrollmentPolicy": {
                "enforceBatchCapacity": False,
                "requireLiveCourse": False,
                "requireBatch": False,
                "requireEmail": True,
                "allowUnpaidSeatHold": False,
                "oneActiveEnrollmentPerCourse": False,
                "allowReenrollAfterDrop": False,
                "autoAssignDefaultBatch": True,
            },
            "paymentPolicy": {
                "currency": "INR",
                "paymentLinkExpiryMinutes": 60,
                "paymentGraceDays": 2,
                "allowLinkRegeneration": False,
                "maxLinkRegenerations": 2,
                "autoDropUnpaidAfterGrace": True,
                "allowManualMarkPaid": False,
                "allowPartialPayments": True,
                "expireUnpaidOrdersAfterDays": 15,
            },
            "demoPolicy": {
                "enabledByDefault": False,
                "defaultMaxPerLearner": 2,
                "defaultCapacity": 10,
                "defaultDurationMinutes": 30,
                "autoApprove": True,
                "sendJoinLink": False,
                "waitlistWhenFull": False,
            },
            "notifications": {
                "enrollmentConfirmed": False,
                "paymentLinkCreated": False,
                "paymentReceived": False,
                "paymentReminder": False,
                "paymentOverdue": False,
                "demoApproved": False,
                "demoWaitlisted": False,
                "demoRejected": False,
                "classStartingSoon": False,
                "classStartingMinutes": 30,
                "refundStatusUpdated": False,
                "coursePublished": False,
                "waitlistJoined": False,
                "quietHoursEnabled": True,
                "quietHoursStart": "22:00",
                "quietHoursEnd": "08:00",
            },
        },
    )
    assert response.status_code == 200, response.text
    settings = response.json()["settings"]
    assert settings["enrollmentPolicy"]["requireEmail"] is True
    assert settings["enrollmentPolicy"]["autoAssignDefaultBatch"] is True
    assert settings["paymentPolicy"]["paymentLinkExpiryMinutes"] == 60
    assert settings["paymentPolicy"]["allowPartialPayments"] is True
    assert settings["demoPolicy"]["autoApprove"] is True
    assert settings["demoPolicy"]["defaultDurationMinutes"] == 30
    assert settings["notifications"]["quietHoursEnabled"] is True
    assert settings["notifications"]["quietHoursStart"] == "22:00"
    assert settings["notifications"]["classStartingMinutes"] == 30

    # Persisted across a fresh read.
    reread = admin_client.get("/api/admin/settings").json()["settings"]
    assert reread["paymentPolicy"]["maxLinkRegenerations"] == 2
    assert reread["notifications"]["enrollmentConfirmed"] is False


def test_patch_escalation_extended_options(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={
            "escalation": {
                "reroute": True,
                "welcome": True,
                "leaveNotice": False,
                "waitingNotice": False,
                "maxReroutes": 5,
                "autoReassignWhenOffline": False,
                "notifyAssigneeEmail": False,
                "notifyAssigneeWhatsapp": True,
                "rules": [],
            }
        },
    )
    assert response.status_code == 200, response.text
    escalation = response.json()["settings"]["escalation"]
    assert escalation["leaveNotice"] is False
    assert escalation["waitingNotice"] is False
    assert escalation["maxReroutes"] == 5
    assert escalation["autoReassignWhenOffline"] is False
    assert escalation["notifyAssigneeWhatsapp"] is True


def test_new_sections_have_defaults(admin_client: TestClient) -> None:
    settings = admin_client.get("/api/admin/settings").json()["settings"]
    assert settings["enrollmentPolicy"]["enforceBatchCapacity"] is True
    assert settings["enrollmentPolicy"]["allowClassAccessWithoutPayment"] is True
    assert settings["paymentPolicy"]["paymentLinkExpiryMinutes"] == 1440
    assert settings["demoPolicy"]["defaultMaxPerLearner"] == 1
    assert settings["notifications"]["paymentReminder"] is True
    assert settings["escalation"]["leaveNotice"] is True
    assert settings["refundPolicy"]["processingDays"] == 5


def test_settings_include_field_schema_for_all_policy_sections(admin_client: TestClient) -> None:
    settings = admin_client.get("/api/admin/settings").json()["settings"]
    schema = settings["fieldSchema"]
    enrollment_fields = {field["key"]: field for field in schema["enrollmentPolicy"]}
    assert enrollment_fields["allowClassAccessWithoutPayment"]["kind"] == "boolean"
    assert enrollment_fields["allowClassAccessWithoutPayment"]["label"]

    payment_fields = {field["key"]: field for field in schema["paymentPolicy"]}
    assert payment_fields["currency"]["kind"] == "select"
    assert payment_fields["currency"]["options"] == ["INR"]
    assert payment_fields["paymentLinkExpiryMinutes"]["kind"] == "number"
    assert payment_fields["paymentLinkExpiryMinutes"]["min"] == 5

    notification_fields = {field["key"]: field for field in schema["notifications"]}
    assert notification_fields["quietHoursStart"]["kind"] == "time"
    # Escalation rules stay a custom table, so only scalar fields are described.
    escalation_keys = {field["key"] for field in schema["escalation"]}
    assert "rules" not in escalation_keys
    assert "leaveNotice" in escalation_keys


def test_patch_allow_class_access_without_payment(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={"enrollmentPolicy": {"allowClassAccessWithoutPayment": False}},
    )
    assert response.status_code == 200, response.text
    assert response.json()["settings"]["enrollmentPolicy"]["allowClassAccessWithoutPayment"] is False


def test_patch_rejects_invalid_policy_bounds(admin_client: TestClient) -> None:
    bad_expiry = admin_client.patch(
        "/api/admin/settings",
        json={"paymentPolicy": {"paymentLinkExpiryMinutes": 1}},
    )
    assert bad_expiry.status_code == 422

    bad_quiet_hours = admin_client.patch(
        "/api/admin/settings",
        json={"notifications": {"quietHoursStart": "25:99"}},
    )
    assert bad_quiet_hours.status_code == 422


def test_patch_rejects_out_of_range_refund_values(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/api/admin/settings",
        json={"refundPolicy": {"autoThreshold": 10, "highValue": 100, "windowDays": 7, "progressLimit": 20}},
    )
    assert response.status_code == 422


# --- Test email ------------------------------------------------------------


def test_test_email_requires_admin(admin_client: TestClient, member_client: TestClient) -> None:
    assert (
        member_client.post("/api/admin/settings/test-email", json={"to": "x@example.com"}).status_code
        == 403
    )


def test_console_provider_logs_instead_of_sending(admin_client: TestClient) -> None:
    admin_client.patch(
        "/api/admin/settings",
        json={"supportEmail": "help@example.com"},
    )
    response = admin_client.post("/api/admin/settings/test-email", json={})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is True
    assert body["provider"] == "console"
    assert body["delivered"] is False


def test_test_email_requires_a_recipient(admin_client: TestClient) -> None:
    admin_client.patch("/api/admin/settings", json={"supportEmail": None})
    response = admin_client.post("/api/admin/settings/test-email", json={})
    assert response.status_code == 400


# --- Branding --------------------------------------------------------------


def test_logo_is_publicly_readable_and_absent_by_default(client: TestClient) -> None:
    assert client.get("/api/branding/logo").status_code == 404


def test_admin_can_upload_and_read_a_logo(admin_client: TestClient) -> None:
    upload = admin_client.put(
        "/api/admin/branding/logo",
        content=b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
        headers={"content-type": "image/svg+xml"},
    )
    assert upload.status_code == 200, upload.text

    fetched = admin_client.get("/api/branding/logo")
    assert fetched.status_code == 200
    assert fetched.headers["content-type"] == "image/svg+xml"
    assert fetched.headers["x-content-type-options"] == "nosniff"
    assert "style-src 'unsafe-inline'" in fetched.headers["content-security-policy"]
    assert fetched.content.startswith(b"<svg")

    etag = fetched.headers["etag"]
    cached = admin_client.get("/api/branding/logo", headers={"if-none-match": etag})
    assert cached.status_code == 304


def test_logo_upload_rejects_bad_type_and_size(admin_client: TestClient) -> None:
    bad_type = admin_client.put(
        "/api/admin/branding/logo",
        content=b"GIF89a",
        headers={"content-type": "image/gif"},
    )
    assert bad_type.status_code == 400

    too_big = admin_client.put(
        "/api/admin/branding/logo",
        content=b"x" * (300 * 1024),
        headers={"content-type": "image/png", "content-length": str(300 * 1024)},
    )
    assert too_big.status_code == 400


def test_logo_upload_requires_admin(client: TestClient, member_client: TestClient) -> None:
    assert (
        member_client.put(
            "/api/admin/branding/logo",
            content=b"<svg/>",
            headers={"content-type": "image/svg+xml"},
        ).status_code
        == 403
    )


def test_admin_can_delete_the_logo(admin_client: TestClient) -> None:
    admin_client.put(
        "/api/admin/branding/logo",
        content=b"<svg/>",
        headers={"content-type": "image/svg+xml"},
    )
    assert admin_client.delete("/api/admin/branding/logo").status_code == 200
    assert admin_client.get("/api/branding/logo").status_code == 404


# --- API keys --------------------------------------------------------------


def test_api_keys_require_admin(client: TestClient, member_client: TestClient) -> None:
    assert member_client.get("/api/admin/api-keys").status_code == 403
    assert (
        member_client.post("/api/admin/api-keys", json={"name": "Kipps"}).status_code == 403
    )


def test_created_key_is_shown_once_and_hashed(admin_client: TestClient) -> None:
    created = admin_client.post("/api/admin/api-keys", json={"name": "Kipps tools"})
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["token"].startswith("kflow_live_")
    assert len(body["token"]) > 30
    assert body["key"]["prefix"].startswith("kflow_live_")
    assert body["key"]["revokedAt"] is None

    listed = admin_client.get("/api/admin/api-keys").json()["keys"]
    assert len(listed) == 1
    assert listed[0]["id"] == body["key"]["id"]
    # The raw token must never appear in list responses.
    assert all(body["token"] not in str(item) for item in listed)


def test_key_can_be_revoked_and_disappears_from_active_list(admin_client: TestClient) -> None:
    key = admin_client.post("/api/admin/api-keys", json={"name": "Kipps"}).json()["key"]
    revoked = admin_client.delete(f"/api/admin/api-keys/{key['id']}")
    assert revoked.status_code == 200
    assert revoked.json()["key"]["revokedAt"] is not None

    assert admin_client.get("/api/admin/api-keys").json()["keys"] == []
    # Revoking again is idempotent.
    again = admin_client.delete(f"/api/admin/api-keys/{key['id']}")
    assert again.status_code == 200


def test_unknown_key_id_404s(admin_client: TestClient) -> None:
    assert admin_client.delete("/api/admin/api-keys/does-not-exist").status_code == 404
