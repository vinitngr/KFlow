from __future__ import annotations

from fastapi.testclient import TestClient

from kflow_db import Contact, CourseBatch, Enrollment, Order
from tests.course_fixtures import create_course
from tests.test_tool_courses_routes import api_key_headers

PATH = "/api/tools/batch"


def _seed_learner(client: TestClient, *, phone: str, course_id: str, batch_id: str, order_status: str | None) -> None:
    with client.app.state.session_factory() as db:
        contact = Contact(name="Learner", phone=phone, email="learner@example.com", source="chat")
        db.add(contact)
        db.flush()
        db.add(
            Enrollment(
                contact_id=contact.id,
                course_id=course_id,
                batch_id=batch_id,
                status="active",
            )
        )
        if order_status is not None:
            db.add(
                Order(
                    id=f"ord-{contact.id[:8]}",
                    contact_id=contact.id,
                    course_id=course_id,
                    status=order_status,
                    amount=2999,
                    currency="INR",
                    payment_url="https://pay.example/secret",
                )
            )
        db.commit()


def test_batch_sections_are_compact_and_never_expose_meet_urls(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    with admin_client.app.state.session_factory() as db:
        batch = db.get(CourseBatch, batch_id)
        batch.holidays = [{"date": "2026-12-25", "label": "Christmas"}]
        db.commit()
    headers = api_key_headers(admin_client)

    overview = admin_client.post(PATH, json={"batchId": batch_id}, headers=headers)
    assert overview.status_code == 200, overview.text
    text = overview.json()["result"]
    assert course["title"] in text
    assert "Evening Cohort" in text
    assert f"Batch ID: {batch_id}" in text
    assert "Mon, Wed, Fri at 19:30" in text
    assert "Seats: 30/30 left" in text
    assert "meet.google.com" not in text

    schedule = admin_client.post(
        PATH, json={"batchId": batch_id, "section": "schedule"}, headers=headers
    ).json()["result"]
    assert "75 min" in schedule
    assert "Asia/Kolkata" in schedule

    holidays = admin_client.post(
        PATH, json={"batchId": batch_id, "section": "holidays"}, headers=headers
    ).json()["result"]
    assert "2026-12-25" in holidays and "Christmas" in holidays

    seats = admin_client.post(
        PATH, json={"batchId": batch_id, "section": "seats"}, headers=headers
    ).json()["result"]
    assert "30/30 left" in seats

    full = admin_client.post(
        PATH, json={"batchId": batch_id, "section": "all"}, headers=headers
    ).json()["result"]
    assert "Overview:" in full and "Holidays:" in full
    assert "meet.google.com" not in full
    assert "section=\"access\"" in full


def test_batch_access_requires_enrollment_and_allowed_payment(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    meet_url = "https://meet.google.com/kflow-b1"
    _seed_learner(
        admin_client,
        phone="+919000000001",
        course_id=course["id"],
        batch_id=batch_id,
        order_status="paid",
    )
    _seed_learner(
        admin_client,
        phone="+919000000002",
        course_id=course["id"],
        batch_id=batch_id,
        order_status="pending",
    )
    headers = api_key_headers(admin_client)

    missing_phone = admin_client.post(
        PATH, json={"batchId": batch_id, "section": "access"}, headers=headers
    )
    assert missing_phone.status_code == 400

    stranger = admin_client.post(
        PATH,
        json={"batchId": batch_id, "section": "access", "phone": "+919000000003"},
        headers=headers,
    )
    assert stranger.status_code == 200, stranger.text
    assert "No active enrollment" in stranger.json()["result"]
    assert meet_url not in stranger.json()["result"]

    paid = admin_client.post(
        PATH,
        json={"batchId": batch_id, "section": "access", "phone": "9000000001"},
        headers=headers,
    )
    assert paid.status_code == 200, paid.text
    assert meet_url in paid.json()["result"]
    assert "Mon, Wed, Fri at 19:30" in paid.json()["result"]

    # Default policy allows pending learners to attend.
    pending = admin_client.post(
        PATH,
        json={"batchId": batch_id, "section": "access", "phone": "+919000000002"},
        headers=headers,
    )
    assert pending.status_code == 200, pending.text
    assert meet_url in pending.json()["result"]

    patch = admin_client.patch(
        "/api/admin/settings",
        json={"enrollmentPolicy": {"allowClassAccessWithoutPayment": False}},
    )
    assert patch.status_code == 200, patch.text
    blocked = admin_client.post(
        PATH,
        json={"batchId": batch_id, "section": "access", "phone": "+919000000002"},
        headers=headers,
    )
    assert blocked.status_code == 200, blocked.text
    assert "payment is still pending" in blocked.json()["result"]
    assert meet_url not in blocked.json()["result"]


def test_batch_rejects_unknown_draft_and_phone_mismatch(admin_client: TestClient) -> None:
    draft = create_course(admin_client)
    course = create_course(admin_client, publish=True)
    headers = api_key_headers(admin_client)

    unknown = admin_client.post(PATH, json={"batchId": "missing"}, headers=headers)
    assert unknown.status_code == 404
    draft_batch = admin_client.post(
        PATH, json={"batchId": draft["batches"][0]["id"]}, headers=headers
    )
    assert draft_batch.status_code == 404

    mismatch = admin_client.post(
        PATH,
        json={"batchId": course["batches"][0]["id"], "section": "overview"},
        headers={**headers, "X-Phone-Number": "+919000000001"},
    )
    assert mismatch.status_code == 200, mismatch.text
    mismatch_access = admin_client.post(
        PATH,
        json={
            "batchId": course["batches"][0]["id"],
            "section": "access",
            "phone": "+919000000002",
        },
        headers={**headers, "X-Phone-Number": "+919000000001"},
    )
    assert mismatch_access.status_code == 400

    unauthorized = admin_client.post(PATH, json={"batchId": course["batches"][0]["id"]})
    assert unauthorized.status_code == 401
