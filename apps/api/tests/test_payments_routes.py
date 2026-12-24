"""Enrollment + order + webhook + agent-tool flow against the real adapter.

HTTP to Razorpay is replaced by an injected fake transport on app.state, while
the real `RazorpayTestGateway` (signature verification, payload parsing) runs.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient
from kflow_api.services.api_keys import generate_api_key
from kflow_db import Contact, Order, utcnow
from kflow_payments.transport import HttpResponse
from sqlalchemy import select

from tests.course_fixtures import create_course

WEBHOOK_SECRET = "whsec_kflow_test"
KEY_ID = "rzp_test_kflow123"
KEY_SECRET = "rzp_secret_kflow"


class FakeTransport:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.fail_status: int | None = None
        self.sequence = 0

    def post(self, url: str, *, json: dict[str, Any], headers, timeout: float) -> HttpResponse:
        self.calls.append({"url": url, "json": json, "headers": dict(headers), "timeout": timeout})
        if self.fail_status is not None:
            return HttpResponse(
                status_code=self.fail_status,
                body={"error": {"code": "BAD_REQUEST", "description": "gateway says no"}},
            )
        self.sequence += 1
        return HttpResponse(
            status_code=200,
            body={
                "id": f"plink_{self.sequence}",
                "short_url": f"https://rzp.io/i/test{self.sequence}",
                "status": "created",
                "amount": json["amount"],
                "currency": json["currency"],
                "expire_by": json["expire_by"],
                "reference_id": json["reference_id"],
            },
        )


def use_gateway(client: TestClient) -> FakeTransport:
    response = client.patch(
        "/api/admin/settings",
        json={
            "paymentGateway": {
                "provider": "razorpay",
                "razorpayKeyId": KEY_ID,
                "razorpayKeySecret": KEY_SECRET,
                "razorpayWebhookSecret": WEBHOOK_SECRET,
            }
        },
    )
    assert response.status_code == 200, response.text
    transport = FakeTransport()
    client.app.state.payment_transport = transport
    return transport


def patch_settings(client: TestClient, **sections: Any) -> None:
    response = client.patch("/api/admin/settings", json=sections)
    assert response.status_code == 200, response.text


def enroll(client: TestClient, course: dict[str, Any], **overrides: Any) -> dict[str, Any]:
    payload = {
        "name": "Asha Rao",
        "phone": "+919999999999",
        "email": "asha@example.com",
        "courseId": course["id"],
        "batchId": course["batches"][0]["id"],
    }
    payload.update(overrides)
    response = client.post("/api/admin/enrollments", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def tool_headers(client: TestClient, phone: str | None = None) -> dict[str, str]:
    with client.app.state.session_factory() as db:
        _, raw_token = generate_api_key(db, name="Kipps agent", created_by=None)
    headers = {"Authorization": f"Bearer {raw_token}"}
    if phone:
        headers["X-Phone-Number"] = phone
    return headers


def webhook_request(
    event: str = "payment_link.paid",
    *,
    event_id: str = "evt_1",
    reference_id: str | None = None,
    link_id: str = "plink_1",
    amount: int = 299900,
    created_at: int | None = None,
    secret: str = WEBHOOK_SECRET,
    signature: str | None = None,
) -> tuple[bytes, dict[str, str]]:
    body = {
        "entity": "event",
        "event": event,
        "contains": ["payment_link", "payment"],
        "payload": {
            "payment_link": {
                "entity": {
                    "id": link_id,
                    "reference_id": reference_id,
                    "status": "paid",
                    "amount": amount,
                    "amount_paid": amount,
                    "currency": "INR",
                }
            },
            "payment": {
                "entity": {
                    "id": "pay_1",
                    "status": "captured",
                    "amount": amount,
                    "currency": "INR",
                }
            },
        },
        "created_at": created_at if created_at is not None else int(time.time()),
    }
    raw = json.dumps(body).encode("utf-8")
    digest = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "X-Razorpay-Signature": signature if signature is not None else digest,
        "X-Razorpay-Event-Id": event_id,
    }
    return raw, headers


def post_webhook(client: TestClient, raw: bytes, headers: dict[str, str]):
    return client.post("/api/payments/webhook", content=raw, headers=headers)


def list_rows(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/admin/enrollments")
    assert response.status_code == 200, response.text
    return response.json()


# --- Gateway settings -------------------------------------------------------


def test_gateway_settings_require_test_keys_and_never_echo_secrets(
    admin_client: TestClient,
) -> None:
    initial = admin_client.get("/api/admin/settings").json()
    assert initial["settings"]["paymentGateway"]["provider"] == "none"
    assert initial["server"]["paymentProvider"] == "none"
    assert initial["server"]["paymentConfigured"] is False
    assert initial["server"]["paymentWebhookUrl"].endswith("/api/payments/webhook")

    live = admin_client.patch(
        "/api/admin/settings",
        json={
            "paymentGateway": {
                "provider": "razorpay",
                "razorpayKeyId": "rzp_live_abc",
                "razorpayKeySecret": KEY_SECRET,
                "razorpayWebhookSecret": WEBHOOK_SECRET,
            }
        },
    )
    assert live.status_code == 400
    assert "live" in live.json()["error"]["message"].lower()

    incomplete = admin_client.patch(
        "/api/admin/settings",
        json={
            "paymentGateway": {
                "provider": "razorpay",
                "razorpayKeyId": KEY_ID,
                "razorpayKeySecret": "",
                "razorpayWebhookSecret": "",
            }
        },
    )
    assert incomplete.status_code == 400

    use_gateway(admin_client)
    settings = admin_client.get("/api/admin/settings").json()
    gateway = settings["settings"]["paymentGateway"]
    assert gateway == {
        "provider": "razorpay",
        "razorpayKeyId": KEY_ID,
        "razorpayKeySecretConfigured": True,
        "razorpayWebhookSecretConfigured": True,
    }
    serialized = json.dumps(settings)
    assert KEY_SECRET not in serialized
    assert WEBHOOK_SECRET not in serialized
    assert settings["server"]["paymentProvider"] == "razorpay"
    assert settings["server"]["paymentConfigured"] is True

    # Saving the provider without re-sending secrets keeps the stored values.
    kept = admin_client.patch(
        "/api/admin/settings",
        json={"paymentGateway": {"provider": "razorpay", "razorpayKeyId": KEY_ID}},
    )
    assert kept.status_code == 200, kept.text
    assert kept.json()["settings"]["paymentGateway"]["razorpayKeySecretConfigured"] is True
    assert kept.json()["settings"]["paymentGateway"]["razorpayWebhookSecretConfigured"] is True


def test_unpaid_course_tag_follows_payment_lifecycle(admin_client: TestClient) -> None:
    from kflow_api.services import tags as tag_service
    from kflow_db import Contact

    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    created = enroll(admin_client, course)
    unpaid_slug = f"unpaid-{course['id'].lower()}"
    enrolled_slug = f"enrolled-{course['id'].lower()}"
    learners = admin_client.get(f"/api/admin/courses/{course['id']}").json()["course"]["learners"]
    assert learners[0]["paymentStatus"] == "unpaid"
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == "+919999999999").one()
        assert [tag.slug for tag in tag_service.contact_tags_for(db, contact.id)] == [
            f"batch-{course['batches'][0]['id'].lower()}",
            "enrolled",
            enrolled_slug,
            unpaid_slug,
        ]
        unpaid = tag_service.unpaid_tag_for_course(db, course["id"])
        assert unpaid is not None and unpaid.type == "payment"

    paid = admin_client.post(f"/api/admin/enrollments/{created['order']['id']}/mark-paid")
    assert paid.status_code == 200, paid.text
    learners = admin_client.get(f"/api/admin/courses/{course['id']}").json()["course"]["learners"]
    assert learners[0]["paymentStatus"] == "paid"
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == "+919999999999").one()
        assert [tag.slug for tag in tag_service.contact_tags_for(db, contact.id)] == [
            f"batch-{course['batches'][0]['id'].lower()}",
            "enrolled",
            enrolled_slug,
        ]

    second = enroll(
        admin_client, course, phone="+918888888888", name="Ravi Kumar"
    )
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == "+918888888888").one()
        assert [tag.slug for tag in tag_service.contact_tags_for(db, contact.id)] == [
            f"batch-{course['batches'][0]['id'].lower()}",
            "enrolled",
            enrolled_slug,
            unpaid_slug,
        ]
    dropped = admin_client.post(f"/api/admin/enrollments/{second['enrollmentId']}/drop")
    assert dropped.status_code == 200, dropped.text
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == "+918888888888").one()
        assert tag_service.contact_tags_for(db, contact.id) == []


def test_enroll_without_gateway_is_503_config_error(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    response = admin_client.post(
        "/api/admin/enrollments",
        json={
            "name": "Asha Rao",
            "phone": "+919999999999",
            "courseId": course["id"],
            "batchId": course["batches"][0]["id"],
        },
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "CONFIG_ERROR"


def test_gateway_upstream_failure_maps_to_502(admin_client: TestClient) -> None:
    transport = use_gateway(admin_client)
    transport.fail_status = 400
    course = create_course(admin_client, publish=True)
    response = admin_client.post(
        "/api/admin/enrollments",
        json={
            "name": "Asha Rao",
            "phone": "+919999999999",
            "courseId": course["id"],
            "batchId": course["batches"][0]["id"],
        },
    )
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "UPSTREAM_ERROR"


# --- Enroll + order + link --------------------------------------------------


def test_admin_enroll_creates_pending_order_link_and_reuses_it(
    admin_client: TestClient,
) -> None:
    transport = use_gateway(admin_client)
    course = create_course(admin_client, publish=True)

    first = enroll(admin_client, course)
    order = first["order"]
    assert first["enrollmentId"]
    assert order["id"].startswith("ORD-")
    assert order["status"] == "pending"
    assert order["amount"] == 2999
    assert order["currency"] == "INR"
    assert order["provider"] == "razorpay"
    assert order["paymentUrl"] == "https://rzp.io/i/test1"
    assert order["overdue"] is False

    assert len(transport.calls) == 1
    call = transport.calls[0]
    assert call["url"].endswith("/payment_links")
    assert call["json"]["amount"] == 299900
    assert call["json"]["currency"] == "INR"
    assert call["json"]["accept_partial"] is False
    assert call["json"]["reference_id"] == f"{order['id']}-L1"
    assert call["json"]["customer"]["contact"] == "+919999999999"
    assert call["json"]["customer"]["email"] == "asha@example.com"

    # Re-running enrollment for the same learner+course reuses the order.
    again = enroll(admin_client, course)
    assert again["order"]["id"] == order["id"]
    assert len(transport.calls) == 1

    rows = list_rows(admin_client)
    assert rows["counts"] == {
        "total": 1,
        "paid": 0,
        "awaiting": 1,
        "overdue": 0,
        "dropped": 0,
    }
    row = rows["rows"][0]
    assert row["id"] == first["enrollmentId"]
    assert row["kind"] == "enrollment"
    assert row["status"] == "active"
    assert row["order"]["id"] == order["id"]
    assert row["actions"]["hasPaymentLink"] is True
    assert row["actions"]["canRegenerateLink"] is True
    assert row["actions"]["canMarkPaid"] is True
    assert row["classAccess"] is True


def test_enroll_enforces_enrollment_policy(admin_client: TestClient) -> None:
    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)

    # Default policy requires a batch.
    missing_batch = admin_client.post(
        "/api/admin/enrollments",
        json={"name": "Asha Rao", "phone": "+919999999999", "courseId": course["id"]},
    )
    assert missing_batch.status_code == 409

    patch_settings(
        admin_client,
        enrollmentPolicy={"requireEmail": True, "requireBatch": True},
    )
    missing_email = admin_client.post(
        "/api/admin/enrollments",
        json={
            "name": "Asha Rao",
            "phone": "+919999999999",
            "courseId": course["id"],
            "batchId": course["batches"][0]["id"],
        },
    )
    assert missing_email.status_code == 400

    created = enroll(admin_client, course)
    assert created["enrollmentId"]

    second_course = create_course(
        admin_client,
        publish=True,
        title="Second Course",
        batches=[
            {
                **course["batches"][0],
                "id": None,
            }
        ],
    )
    assert second_course["id"]


def test_unpaid_seat_hold_off_creates_order_only_row_until_paid(
    admin_client: TestClient,
) -> None:
    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    patch_settings(
        admin_client,
        enrollmentPolicy={"requireBatch": True, "allowUnpaidSeatHold": False},
    )

    created = enroll(admin_client, course)
    assert created["enrollmentId"] is None
    order = created["order"]

    rows = list_rows(admin_client)
    assert rows["counts"]["total"] == 1
    row = rows["rows"][0]
    assert row["id"] == order["id"]
    assert row["kind"] == "order"
    assert row["status"] == "pending"
    assert row["order"]["overdue"] is False

    raw, headers = webhook_request(
        event_id="evt_order_only_paid",
        reference_id=f"{order['id']}-L1",
        amount=order["amount"] * 100,
    )
    ack = post_webhook(admin_client, raw, headers)
    assert ack.status_code == 200, ack.text
    assert ack.json() == {
        "ok": True,
        "duplicate": False,
        "applied": True,
        "orderStatus": "paid",
    }

    rows = list_rows(admin_client)
    row = rows["rows"][0]
    assert row["kind"] == "enrollment"
    assert row["status"] == "active"
    assert row["order"]["status"] == "paid"
    assert row["order"]["paidAmount"] == 2999.0
    assert row["order"]["paidAt"] is not None
    assert rows["counts"]["paid"] == 1


# --- Webhook verification + application -------------------------------------


def test_webhook_paid_is_verified_applied_and_deduplicated(
    admin_client: TestClient,
) -> None:
    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    order = enroll(admin_client, course)["order"]

    raw, headers = webhook_request(
        event_id="evt_paid_1",
        reference_id=f"{order['id']}-L1",
        amount=299900,
    )
    first = post_webhook(admin_client, raw, headers)
    assert first.status_code == 200, first.text
    assert first.json() == {
        "ok": True,
        "duplicate": False,
        "applied": True,
        "orderStatus": "paid",
    }

    # Same event id again (provider retry) → duplicate, no second effect.
    duplicate = post_webhook(admin_client, raw, headers)
    assert duplicate.status_code == 200
    assert duplicate.json()["duplicate"] is True
    assert duplicate.json()["applied"] is False

    row = list_rows(admin_client)["rows"][0]
    assert row["order"]["status"] == "paid"
    assert row["order"]["paidAmount"] == 2999.0
    assert row["status"] == "active"
    assert row["actions"]["canRegenerateLink"] is False
    assert row["actions"]["canMarkPaid"] is False


def test_webhook_rejects_bad_signature_missing_id_and_replay(admin_client: TestClient) -> None:
    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    order = enroll(admin_client, course)["order"]

    raw, headers = webhook_request(
        event_id="evt_bad_sig",
        reference_id=f"{order['id']}-L1",
        signature="deadbeef",
    )
    bad_sig = post_webhook(admin_client, raw, headers)
    assert bad_sig.status_code == 401
    assert bad_sig.json()["error"]["code"] == "INVALID_SIGNATURE"

    raw, headers = webhook_request(event_id="evt_missing_id", reference_id=f"{order['id']}-L1")
    headers.pop("X-Razorpay-Event-Id")
    missing_id = post_webhook(admin_client, raw, headers)
    assert missing_id.status_code == 401

    raw, headers = webhook_request(
        event_id="evt_old",
        reference_id=f"{order['id']}-L1",
        created_at=int(time.time()) - 3 * 86400,
    )
    replay = post_webhook(admin_client, raw, headers)
    assert replay.status_code == 400
    assert replay.json()["error"]["code"] == "REPLAY_REJECTED"

    assert list_rows(admin_client)["rows"][0]["order"]["status"] == "pending"


def test_webhook_requires_configured_gateway(admin_client: TestClient) -> None:
    admin_client.app.state.payment_transport = FakeTransport()
    raw, headers = webhook_request(event_id="evt_no_gateway")
    response = post_webhook(admin_client, raw, headers)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "CONFIG_ERROR"


def test_partial_payment_respects_policy(admin_client: TestClient) -> None:
    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    order = enroll(admin_client, course)["order"]

    # Default: partial payments disabled, short payment is ignored.
    raw, headers = webhook_request(
        event_id="evt_partial_blocked",
        reference_id=f"{order['id']}-L1",
        amount=100000,
    )
    blocked = post_webhook(admin_client, raw, headers)
    assert blocked.status_code == 200
    assert blocked.json()["applied"] is False
    assert list_rows(admin_client)["rows"][0]["order"]["status"] == "pending"

    patch_settings(admin_client, paymentPolicy={"allowPartialPayments": True})
    raw, headers = webhook_request(
        event_id="evt_partial_ok",
        reference_id=f"{order['id']}-L1",
        amount=100000,
    )
    partial = post_webhook(admin_client, raw, headers)
    assert partial.json()["applied"] is True
    assert partial.json()["orderStatus"] == "pending"
    row = list_rows(admin_client)["rows"][0]
    assert row["order"]["status"] == "pending"
    assert row["order"]["paidAmount"] == 1000.0

    # Full payment on a later event still completes the order.
    raw, headers = webhook_request(
        event_id="evt_partial_full",
        reference_id=f"{order['id']}-L1",
        amount=299900,
    )
    paid = post_webhook(admin_client, raw, headers)
    assert paid.json()["orderStatus"] == "paid"
    assert list_rows(admin_client)["rows"][0]["order"]["status"] == "paid"


def test_failed_payment_event_marks_order_failed_and_keeps_seat(
    admin_client: TestClient,
) -> None:
    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    order = enroll(admin_client, course)["order"]

    raw, headers = webhook_request(
        event="payment.failed",
        event_id="evt_failed_1",
        reference_id=f"{order['id']}-L1",
    )
    failed = post_webhook(admin_client, raw, headers)
    assert failed.status_code == 200
    assert failed.json() == {
        "ok": True,
        "duplicate": False,
        "applied": True,
        "orderStatus": "failed",
    }
    row = list_rows(admin_client)["rows"][0]
    assert row["order"]["status"] == "failed"
    assert row["status"] == "active"
    assert row["actions"]["canRegenerateLink"] is True


# --- Regenerate link / mark paid / drop -------------------------------------


def test_regenerate_link_respects_policy_and_old_reference_still_pays(
    admin_client: TestClient,
) -> None:
    transport = use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    order = enroll(admin_client, course)["order"]

    regen = admin_client.post(f"/api/admin/enrollments/{order['id']}/payment-link")
    assert regen.status_code == 200, regen.text
    updated = regen.json()["order"]
    assert updated["id"] == order["id"]
    assert updated["paymentUrl"] == "https://rzp.io/i/test2"
    assert updated["linkRegenerations"] == 1
    assert transport.calls[-1]["json"]["reference_id"] == f"{order['id']}-L2"

    # A webhook for the original link still resolves to the same order.
    raw, headers = webhook_request(
        event_id="evt_old_link_paid",
        reference_id=f"{order['id']}-L1",
        amount=order["amount"] * 100,
    )
    paid = post_webhook(admin_client, raw, headers)
    assert paid.json()["applied"] is True
    assert paid.json()["orderStatus"] == "paid"

    # Disabled policy refuses regeneration on a fresh order.
    patch_settings(
        admin_client,
        paymentPolicy={"allowLinkRegeneration": False, "maxLinkRegenerations": 0},
    )
    second = enroll(admin_client, course, phone="+918888888888", name="Ravi Kumar")["order"]
    refused = admin_client.post(f"/api/admin/enrollments/{second['id']}/payment-link")
    assert refused.status_code == 409

    # Cap policy refuses after max regenerations.
    patch_settings(
        admin_client,
        paymentPolicy={"allowLinkRegeneration": True, "maxLinkRegenerations": 1},
    )
    first = admin_client.post(f"/api/admin/enrollments/{second['id']}/payment-link")
    assert first.status_code == 200, first.text
    capped = admin_client.post(f"/api/admin/enrollments/{second['id']}/payment-link")
    assert capped.status_code == 409


def test_regenerate_link_uses_fresh_expiry_from_now(admin_client: TestClient) -> None:
    transport = use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    order = enroll(admin_client, course)["order"]

    # Simulate an order whose previous payment link has already expired.
    with admin_client.app.state.session_factory() as db:
        row = db.get(Order, order["id"])
        assert row is not None
        row.link_expires_at = utcnow() - timedelta(hours=2)
        db.commit()

    before = int(time.time())
    regen = admin_client.post(f"/api/admin/enrollments/{order['id']}/payment-link")
    after = int(time.time())
    assert regen.status_code == 200, regen.text
    updated = regen.json()["order"]
    assert updated["linkRegenerations"] == 1

    expire_by = transport.calls[-1]["json"]["expire_by"]
    expected_minutes = 1440 * 60
    assert before + expected_minutes <= expire_by <= after + expected_minutes
    assert expire_by >= after + 15 * 60
    assert updated["linkExpiresAt"] is not None


def test_manual_mark_paid_respects_policy(admin_client: TestClient) -> None:
    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    order = enroll(admin_client, course)["order"]

    result = admin_client.post(f"/api/admin/enrollments/{order['id']}/mark-paid")
    assert result.status_code == 200, result.text
    row = result.json()["row"]
    assert row["order"]["status"] == "paid"
    assert row["order"]["paidAmount"] == 2999.0
    assert row["status"] == "active"

    patch_settings(admin_client, paymentPolicy={"allowManualMarkPaid": False})
    second = enroll(admin_client, course, phone="+918888888888", name="Ravi Kumar")["order"]
    refused = admin_client.post(f"/api/admin/enrollments/{second['id']}/mark-paid")
    assert refused.status_code == 409


def test_drop_releases_seat_and_cancels_pending_order(admin_client: TestClient) -> None:
    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    created = enroll(admin_client, course)
    order = created["order"]

    dropped = admin_client.post(f"/api/admin/enrollments/{created['enrollmentId']}/drop")
    assert dropped.status_code == 200, dropped.text
    assert dropped.json()["removedId"] == created["enrollmentId"]

    row = list_rows(admin_client)["rows"][0]
    assert row["id"] == created["enrollmentId"]
    assert row["status"] == "dropped"
    assert row["order"]["status"] == "cancelled"


def test_sweeper_drops_unpaid_order_after_grace_when_enabled(
    admin_client: TestClient,
) -> None:
    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    order = enroll(admin_client, course)["order"]
    _age_order(admin_client, order["id"], days=10)

    # Default: autoDropUnpaidAfterGrace is off, inside the 30-day hard expiry
    # → the seat stays held even though the grace period is over.
    row = list_rows(admin_client)["rows"][0]
    assert row["status"] == "active"
    assert row["order"]["overdue"] is True
    assert list_rows(admin_client)["counts"]["overdue"] == 1

    patch_settings(admin_client, paymentPolicy={"autoDropUnpaidAfterGrace": True})
    rows = list_rows(admin_client)
    row = rows["rows"][0]
    assert row["status"] == "dropped"
    assert row["order"]["status"] == "cancelled"
    assert rows["counts"]["overdue"] == 0


def test_sweeper_expires_old_unpaid_orders_hard_backstop(admin_client: TestClient) -> None:
    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    order = enroll(admin_client, course)["order"]
    _age_order(admin_client, order["id"], days=40)

    rows = list_rows(admin_client)
    row = rows["rows"][0]
    assert row["status"] == "dropped"
    assert row["order"]["status"] == "cancelled"


def _age_order(client: TestClient, order_id: str, *, days: int) -> None:
    with client.app.state.session_factory() as db:
        order = db.get(Order, order_id)
        assert order is not None
        order.created_at = utcnow() - timedelta(days=days)
        order.link_expires_at = utcnow() - timedelta(days=max(days - 1, 1))
        db.commit()


# --- Agent tools (phone-locked) ---------------------------------------------


def test_tool_enroll_check_status_and_regenerate(admin_client: TestClient) -> None:
    transport = use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    phone = "+919999999999"

    # No API key → 401.
    unauth = admin_client.post(
        "/api/tools/enroll_learner",
        headers={"X-Phone-Number": phone},
        json={"name": "Asha Rao", "courseId": course["id"], "batchId": batch_id},
    )
    assert unauth.status_code == 401

    headers = tool_headers(admin_client, phone)
    # Email is required on the agent tool (Google Meet allow-list).
    missing_email = admin_client.post(
        "/api/tools/enroll_learner",
        headers=headers,
        json={"name": "Asha Rao", "courseId": course["id"], "batchId": batch_id},
    )
    assert missing_email.status_code == 422

    # Phone identity is required.
    raw = admin_client.post(
        "/api/tools/enroll_learner",
        headers=tool_headers(admin_client),
        json={
            "name": "Asha Rao",
            "email": "asha@example.com",
            "courseId": course["id"],
            "batchId": batch_id,
        },
    )
    assert raw.status_code == 400

    # Header/body phone mismatch is rejected.
    mismatch = admin_client.post(
        "/api/tools/enroll_learner",
        headers=headers,
        json={
            "name": "Asha Rao",
            "phone": "+918888888888",
            "email": "asha@example.com",
            "courseId": course["id"],
            "batchId": batch_id,
        },
    )
    assert mismatch.status_code == 400
    assert mismatch.json()["error"]["code"] == "PHONE_MISMATCH"

    enrolled = admin_client.post(
        "/api/tools/enroll_learner",
        headers=headers,
        json={
            "name": "Asha Rao",
            "email": "asha@example.com",
            "courseId": course["id"],
            "batchId": batch_id,
            "idempotencyKey": "wa-enroll-1",
        },
    )
    assert enrolled.status_code == 200, enrolled.text
    body = enrolled.json()
    assert body["tool"] == "enroll_learner"
    assert body["orderStatus"] == "pending"
    assert body["paymentUrl"] == "https://rzp.io/i/test1"
    assert transport.calls[-1]["json"]["customer"]["email"] == "asha@example.com"
    # Agent shapes stay slim: no internal enrollment ids or policy internals.
    assert "enrollmentId" not in body
    assert "overdue" not in json.dumps(body)

    # Idempotent retry returns the same order without a new gateway call.
    retry = admin_client.post(
        "/api/tools/enroll_learner",
        headers=headers,
        json={
            "name": "Asha Rao",
            "email": "asha@example.com",
            "courseId": course["id"],
            "batchId": batch_id,
            "idempotencyKey": "wa-enroll-1",
        },
    )
    assert retry.json()["orderId"] == body["orderId"]

    wrong_phone_retry = admin_client.post(
        "/api/tools/enroll_learner",
        headers=tool_headers(admin_client, "+917777777777"),
        json={
            "name": "Other Learner", "email": "other@example.com",
            "courseId": course["id"], "batchId": batch_id,
            "idempotencyKey": "wa-enroll-1",
        },
    )
    assert wrong_phone_retry.status_code == 200, wrong_phone_retry.text
    assert wrong_phone_retry.json()["outcome"] == "not_allowed"
    assert "different enrollment" in wrong_phone_retry.json()["summary"].lower()

    status = admin_client.post(
        "/api/tools/check_payment_status",
        headers=headers,
        json={"courseId": course["id"]},
    )
    assert status.status_code == 200, status.text
    assert status.json()["order"]["status"] == "pending"
    assert status.json()["order"]["paid"] is False
    assert "awaiting" in status.json()["summary"].lower()
    assert set(status.json()["order"].keys()) == {
        "orderId", "status", "amount", "currency", "paid", "paymentUrl",
    }

    # Phone lock: another number cannot read this order by id.
    other = admin_client.post(
        "/api/tools/check_payment_status",
        headers=tool_headers(admin_client, "+917777777777"),
        json={"orderId": body["orderId"]},
    )
    assert other.status_code == 404

    # Another number has no order for the course.
    other_course = admin_client.post(
        "/api/tools/check_payment_status",
        headers=tool_headers(admin_client, "+917777777777"),
        json={"courseId": course["id"]},
    )
    assert other_course.status_code == 200
    assert other_course.json()["order"] is None

    # Webhook pays the order; the tool reports gateway truth.
    raw, wh_headers = webhook_request(
        event_id="evt_tool_paid",
        reference_id=f"{body['orderId']}-L1",
        amount=299900,
    )
    assert post_webhook(admin_client, raw, wh_headers).json()["applied"] is True
    paid_status = admin_client.post(
        "/api/tools/check_payment_status",
        headers=headers,
        json={"courseId": course["id"]},
    )
    assert paid_status.json()["order"]["paid"] is True
    assert paid_status.json()["order"]["status"] == "paid"

    # A paid learner receives a successful explanation, not another payment link.
    gateway_calls = len(transport.calls)
    duplicate = admin_client.post(
        "/api/tools/enroll_learner",
        headers=headers,
        json={
            "name": "Asha Rao", "email": "different@example.com",
            "courseId": course["id"], "batchId": batch_id,
            "idempotencyKey": "new-attempt-after-payment",
        },
    )
    assert duplicate.status_code == 200, duplicate.text
    assert duplicate.json()["outcome"] == "already_enrolled"
    assert duplicate.json()["paymentUrl"] is None
    assert "already" in duplicate.json()["summary"].lower()
    assert len(transport.calls) == gateway_calls

    duplicate_order = admin_client.post(
        "/api/tools/create_order",
        headers=headers,
        json={"courseId": course["id"], "batchId": batch_id},
    )
    assert duplicate_order.status_code == 200, duplicate_order.text
    assert duplicate_order.json()["outcome"] == "already_enrolled"
    assert duplicate_order.json()["paymentUrl"] is None
    assert len(transport.calls) == gateway_calls

    with admin_client.app.state.session_factory() as db:
        contact = db.scalar(select(Contact).where(Contact.phone == phone))
        assert contact is not None
        assert contact.email == "asha@example.com"


def test_tool_enroll_accepts_kipps_blank_name_and_optional_blanks(
    admin_client: TestClient,
) -> None:
    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    phone = "+918112248984"
    headers = tool_headers(admin_client, phone)
    created_contact = admin_client.post(
        "/api/admin/contacts",
        json={"name": "Vinit", "phone": phone},
    )
    assert created_contact.status_code == 201, created_contact.text

    enrolled = admin_client.post(
        "/api/tools/enroll_learner",
        headers=headers,
        json={
            "name": "",
            "phone": phone,
            "email": "vinitnagar56@gmail.com",
            "courseId": course["id"],
            "batchId": batch_id,
            "idempotencyKey": "",
        },
    )
    assert enrolled.status_code == 200, enrolled.text
    assert enrolled.json()["orderStatus"] == "pending"

    with admin_client.app.state.session_factory() as db:
        contact = db.scalar(select(Contact).where(Contact.phone == phone))
        assert contact is not None
        assert contact.name == "Vinit"


def test_tool_enroll_uses_latest_email_for_google_meet(admin_client: TestClient) -> None:
    transport = use_gateway(admin_client)
    first = create_course(admin_client, publish=True)
    second = create_course(admin_client, publish=True)
    phone = "+919999999999"
    headers = tool_headers(admin_client, phone)

    first_enroll = admin_client.post(
        "/api/tools/enroll_learner",
        headers=headers,
        json={
            "name": "Asha Rao",
            "email": "asha.old@example.com",
            "courseId": first["id"],
            "batchId": first["batches"][0]["id"],
        },
    )
    assert first_enroll.status_code == 200, first_enroll.text

    second_enroll = admin_client.post(
        "/api/tools/enroll_learner",
        headers=headers,
        json={
            "name": "Asha Rao",
            "email": "asha.meet@example.com",
            "courseId": second["id"],
            "batchId": second["batches"][0]["id"],
        },
    )
    assert second_enroll.status_code == 200, second_enroll.text
    assert transport.calls[-1]["json"]["customer"]["email"] == "asha.meet@example.com"

    with admin_client.app.state.session_factory() as db:
        contact = db.scalar(select(Contact).where(Contact.phone == phone))
        assert contact is not None
        assert contact.email == "asha.meet@example.com"


def test_tool_regenerate_link_and_create_order(admin_client: TestClient) -> None:
    transport = use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    phone = "+919999999999"
    headers = tool_headers(admin_client, phone)

    enrolled = admin_client.post(
        "/api/tools/enroll_learner",
        headers=headers,
        json={
            "name": "Asha Rao",
            "email": "asha@example.com",
            "courseId": course["id"],
            "batchId": batch_id,
        },
    ).json()

    created = admin_client.post(
        "/api/tools/create_order",
        headers=headers,
        json={"courseId": course["id"], "batchId": batch_id},
    )
    assert created.status_code == 200, created.text
    assert created.json()["tool"] == "create_order"
    assert created.json()["orderId"] == enrolled["orderId"]

    regen = admin_client.post(
        "/api/tools/regenerate_payment_link",
        headers=headers,
        json={"orderId": enrolled["orderId"]},
    )
    assert regen.status_code == 200, regen.text
    assert regen.json()["paymentUrl"] == "https://rzp.io/i/test2"
    assert transport.calls[-1]["json"]["reference_id"] == f"{enrolled['orderId']}-L2"

    # Unknown learner cannot create an order.
    unknown = admin_client.post(
        "/api/tools/create_order",
        headers=tool_headers(admin_client, "+916666666666"),
        json={"courseId": course["id"], "batchId": batch_id},
    )
    assert unknown.status_code == 200, unknown.text
    assert unknown.json()["outcome"] == "not_allowed"
    assert "enroll_learner" in unknown.json()["summary"]


# --- Existing manual enrollment path honors policy ---------------------------


def test_manual_enrollment_honors_require_email_and_reenroll_policy(
    admin_client: TestClient,
) -> None:
    course = create_course(admin_client, publish=True)
    path = f"/api/admin/courses/{course['id']}/learners"
    batch_id = course["batches"][0]["id"]

    # Default: no batch → rejected by requireBatch.
    no_batch = admin_client.post(path, json={"name": "Asha Rao", "phone": "+919999999999"})
    assert no_batch.status_code == 409

    # Auto-assign picks the open batch when enabled.
    patch_settings(
        admin_client,
        enrollmentPolicy={"requireBatch": True, "autoAssignDefaultBatch": True},
    )
    auto = admin_client.post(path, json={"name": "Asha Rao", "phone": "+919999999999"})
    assert auto.status_code == 201, auto.text
    learner = auto.json()["learner"]
    assert learner["batchId"] == batch_id

    # Drop, disable re-enrollment → refused.
    admin_client.post(f"/api/admin/enrollments/{learner['id']}/drop")
    patch_settings(
        admin_client,
        enrollmentPolicy={"requireBatch": True, "allowReenrollAfterDrop": False},
    )
    again = admin_client.post(
        path,
        json={"name": "Asha Rao", "phone": "+919999999999", "batchId": batch_id},
    )
    assert again.status_code == 409

    # Require email blocks enrollments without one.
    patch_settings(
        admin_client,
        enrollmentPolicy={"requireBatch": True, "requireEmail": True},
    )
    other = create_course(admin_client, publish=True)
    no_email = admin_client.post(
        f"/api/admin/courses/{other['id']}/learners",
        json={
            "name": "Ravi Kumar",
            "phone": "+918888888888",
            "batchId": other["batches"][0]["id"],
        },
    )
    assert no_email.status_code == 400
    with_email = admin_client.post(
        f"/api/admin/courses/{other['id']}/learners",
        json={
            "name": "Ravi Kumar",
            "phone": "+918888888888",
            "email": "ravi@example.com",
            "batchId": other["batches"][0]["id"],
        },
    )
    assert with_email.status_code == 201, with_email.text


def test_attendance_blocked_for_unpaid_order_when_class_access_disabled(
    admin_client: TestClient,
) -> None:
    use_gateway(admin_client)
    course = create_course(admin_client, publish=True)
    created = enroll(admin_client, course)
    batch_id = course["batches"][0]["id"]
    learner_id = created["enrollmentId"]

    attendance = f"/api/admin/courses/{course['id']}/batches/{batch_id}/attendance"
    body = {"learnerId": learner_id, "date": "2026-12-12", "mark": "present"}
    assert admin_client.post(attendance, json=body).status_code == 200

    patch_settings(
        admin_client,
        enrollmentPolicy={
            "requireBatch": True,
            "allowClassAccessWithoutPayment": False,
        },
    )
    response = admin_client.post(attendance, json={**body, "date": "2026-12-13"})
    assert response.status_code == 409

    row = list_rows(admin_client)["rows"][0]
    assert row["classAccess"] is False
