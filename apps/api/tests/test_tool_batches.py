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


def test_batch_sections_are_structured_and_never_expose_meet_urls(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    with admin_client.app.state.session_factory() as db:
        batch = db.get(CourseBatch, batch_id)
        batch.holidays = [{"date": "2026-12-25", "label": "Christmas"}]
        db.commit()
    headers = api_key_headers(admin_client)

    overview = admin_client.post(PATH, json={"batchId": batch_id}, headers=headers)
    assert overview.status_code == 200, overview.text
    body = overview.json()
    assert body["ok"] is True
    assert body["batchId"] == batch_id
    assert body["batchName"] == "Evening Cohort"
    assert body["status"] == "enrolling"
    assert body["courseId"] == course["id"]
    assert body["courseTitle"] == course["title"]
    assert body["section"] == "overview"
    assert body["schedule"]["days"] == [1, 3, 5]
    assert body["schedule"]["startTime"] == "19:30"
    assert body["schedule"]["durationMinutes"] == 75
    assert body["schedule"]["timezone"] == "Asia/Kolkata"
    assert body["seats"] == {"capacity": 30, "enrolled": 0, "seatsLeft": 30}
    assert body["holidays"] is None
    assert "meetUrl" not in overview.text
    assert "meet.google.com" not in overview.text

    schedule = admin_client.post(
        PATH, json={"batchId": batch_id, "section": "schedule"}, headers=headers
    ).json()
    assert schedule["schedule"]["durationMinutes"] == 75
    assert schedule["schedule"]["timezone"] == "Asia/Kolkata"
    assert schedule["seats"] is None

    holidays = admin_client.post(
        PATH, json={"batchId": batch_id, "section": "holidays"}, headers=headers
    ).json()
    assert holidays["holidays"] == [{"date": "2026-12-25", "label": "Christmas"}]

    seats = admin_client.post(
        PATH, json={"batchId": batch_id, "section": "seats"}, headers=headers
    ).json()
    assert seats["seats"]["seatsLeft"] == 30

    full = admin_client.post(
        PATH, json={"batchId": batch_id, "section": "all"}, headers=headers
    ).json()
    assert full["section"] == "all"
    assert full["schedule"] is not None
    assert full["seats"] is not None
    assert full["holidays"] == [{"date": "2026-12-25", "label": "Christmas"}]
    assert 'section="access"' in full["note"]
    assert "meet.google.com" not in str(full)
    assert "meetUrl" not in full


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
    assert stranger.json()["access"]["allowed"] is False
    assert "No active enrollment" in stranger.json()["access"]["reason"]
    assert stranger.json()["access"]["meetUrl"] is None
    assert meet_url not in stranger.text

    paid = admin_client.post(
        PATH,
        json={"batchId": batch_id, "section": "access", "phone": "9000000001"},
        headers=headers,
    )
    assert paid.status_code == 200, paid.text
    paid_body = paid.json()
    assert paid_body["access"]["allowed"] is True
    assert paid_body["access"]["meetUrl"] == meet_url
    assert paid_body["schedule"]["days"] == [1, 3, 5]
    assert paid_body["schedule"]["startTime"] == "19:30"

    # Default policy allows pending learners to attend.
    pending = admin_client.post(
        PATH,
        json={"batchId": batch_id, "section": "access", "phone": "+919000000002"},
        headers=headers,
    )
    assert pending.status_code == 200, pending.text
    assert pending.json()["access"]["meetUrl"] == meet_url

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
    assert blocked.json()["access"]["allowed"] is False
    assert "payment is still pending" in blocked.json()["access"]["reason"]
    assert blocked.json()["access"]["meetUrl"] is None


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
