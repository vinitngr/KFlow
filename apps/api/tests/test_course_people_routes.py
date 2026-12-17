from __future__ import annotations

from fastapi.testclient import TestClient
from kflow_db import DemoJoiner

from tests.course_fixtures import course_payload, create_course

# --- Learners ---------------------------------------------------------------


def test_enroll_learner_creates_a_reusable_contact(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    path = f"/api/admin/courses/{course['id']}/learners"

    response = admin_client.post(
        path,
        json={"name": "Asha Rao", "phone": "+919999999999", "email": "asha@example.com", "batchId": batch_id},
    )
    assert response.status_code == 201, response.text
    learner = response.json()["learner"]
    assert learner["name"] == "Asha Rao"
    assert learner["paymentStatus"] == "none"
    assert learner["batchId"] == batch_id
    assert learner["source"] == "manual"
    assert learner["attendance"] == {}

    # Same contact, same course → conflict.
    duplicate = admin_client.post(path, json={"name": "Asha R", "phone": "+919999999999"})
    assert duplicate.status_code == 409

    # Same contact, another course → a second enrollment on one contact.
    # A different entered name must not rename the existing contact by phone.
    second = create_course(admin_client, publish=True)
    again = admin_client.post(
        f"/api/admin/courses/{second['id']}/learners",
        json={
            "name": "Arjun Rao",
            "phone": "+919999999999",
            "batchId": second["batches"][0]["id"],
        },
    )
    assert again.status_code == 201, again.text
    assert again.json()["learner"]["name"] == "Asha Rao"

    contacts = admin_client.get("/api/admin/contacts", params={"search": "9999999999"})
    assert contacts.status_code == 200
    assert contacts.json()["total"] == 1
    assert contacts.json()["contacts"][0]["name"] == "Asha Rao"
    assert len(contacts.json()["contacts"][0]["enrollments"]) == 2


def test_enroll_rejects_draft_course(admin_client: TestClient) -> None:
    course = create_course(admin_client)
    path = f"/api/admin/courses/{course['id']}/learners"
    batch_id = course["batches"][0]["id"]

    response = admin_client.post(
        path,
        json={"name": "Asha Rao", "phone": "+919999999999", "batchId": batch_id},
    )
    assert response.status_code == 409
    assert "not live" in response.json()["error"]["message"].lower()
    detail = admin_client.get(f"/api/admin/courses/{course['id']}").json()["course"]
    assert detail["learners"] == []


def test_enroll_rejects_full_and_closed_batches(admin_client: TestClient) -> None:
    batch = {**course_payload()["batches"][0], "capacity": 1}
    course = create_course(admin_client, publish=True, batches=[batch])
    batch_id = course["batches"][0]["id"]
    path = f"/api/admin/courses/{course['id']}/learners"

    first = admin_client.post(
        path,
        json={"name": "Asha Rao", "phone": "+919999999999", "batchId": batch_id},
    )
    assert first.status_code == 201, first.text

    full = admin_client.post(
        path,
        json={"name": "Ravi Kumar", "phone": "+918888888888", "batchId": batch_id},
    )
    assert full.status_code == 409
    assert "full" in full.json()["error"]["message"].lower()

    reopened = create_course(admin_client, publish=True)
    closed_batch_id = reopened["batches"][0]["id"]
    patched = admin_client.patch(
        f"/api/admin/courses/{reopened['id']}/batches/{closed_batch_id}",
        json={"status": "active"},
    )
    assert patched.status_code == 200
    closed = admin_client.post(
        f"/api/admin/courses/{reopened['id']}/learners",
        json={"name": "Meera Iyer", "phone": "+917777777777", "batchId": closed_batch_id},
    )
    assert closed.status_code == 409
    assert "not open" in closed.json()["error"]["message"].lower()


def test_assign_batch_must_have_a_seat(admin_client: TestClient) -> None:
    batch = {**course_payload()["batches"][0], "capacity": 1}
    course = create_course(admin_client, publish=True, batches=[batch])
    batch_id = course["batches"][0]["id"]
    path = f"/api/admin/courses/{course['id']}/learners"

    assert admin_client.post(
        path, json={"name": "Asha Rao", "phone": "+919999999999", "batchId": batch_id}
    ).status_code == 201
    # Allow unassigned enrollment so we can test moving it into a full batch.
    assert admin_client.patch(
        "/api/admin/settings",
        json={"enrollmentPolicy": {"requireBatch": False}},
    ).status_code == 200
    unassigned = admin_client.post(
        path, json={"name": "Ravi Kumar", "phone": "+918888888888"}
    ).json()["learner"]

    moved = admin_client.patch(
        f"/api/admin/courses/{course['id']}/learners/{unassigned['id']}/batch",
        json={"batchId": batch_id},
    )
    assert moved.status_code == 409


def test_assign_and_clear_a_learners_batch(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    path = f"/api/admin/courses/{course['id']}"
    batch_id = course["batches"][0]["id"]
    learner = admin_client.post(
        f"{path}/learners",
        json={"name": "Asha Rao", "phone": "+919999999999", "batchId": batch_id},
    ).json()["learner"]
    assert learner["batchId"] == batch_id

    assigned = admin_client.patch(
        f"{path}/learners/{learner['id']}/batch", json={"batchId": batch_id}
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["learner"]["batchId"] == batch_id

    cleared = admin_client.patch(f"{path}/learners/{learner['id']}/batch", json={"batchId": None})
    assert cleared.status_code == 200
    assert cleared.json()["learner"]["batchId"] is None


def test_assign_batch_must_exist_on_the_course(admin_client: TestClient) -> None:
    first = create_course(admin_client, publish=True)
    second = create_course(admin_client, publish=True)
    learner = admin_client.post(
        f"/api/admin/courses/{first['id']}/learners",
        json={
            "name": "Asha Rao",
            "phone": "+919999999999",
            "batchId": first["batches"][0]["id"],
        },
    ).json()["learner"]

    response = admin_client.patch(
        f"/api/admin/courses/{first['id']}/learners/{learner['id']}/batch",
        json={"batchId": second["batches"][0]["id"]},
    )
    assert response.status_code == 404


# --- Attendance -------------------------------------------------------------


def test_mark_attendance_upserts_per_day(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    learner = admin_client.post(
        f"/api/admin/courses/{course['id']}/learners",
        json={"name": "Asha Rao", "phone": "+919999999999", "batchId": batch_id},
    ).json()["learner"]

    path = f"/api/admin/courses/{course['id']}/batches/{batch_id}/attendance"
    body = {"learnerId": learner["id"], "date": "2026-12-12", "mark": "present"}
    marked = admin_client.post(path, json=body)
    assert marked.status_code == 200, marked.text
    assert marked.json()["learner"]["attendance"] == {"2026-12-12": "present"}

    # Same day again → update, not a second row.
    updated = admin_client.post(path, json={**body, "mark": "excused"})
    assert updated.status_code == 200
    assert updated.json()["learner"]["attendance"] == {"2026-12-12": "excused"}

    detail = admin_client.get(f"/api/admin/courses/{course['id']}")
    assert detail.json()["course"]["learners"][0]["attendance"] == {"2026-12-12": "excused"}


def test_attendance_requires_the_learner_in_the_batch(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    assert admin_client.patch(
        "/api/admin/settings",
        json={"enrollmentPolicy": {"requireBatch": False}},
    ).status_code == 200
    learner = admin_client.post(
        f"/api/admin/courses/{course['id']}/learners",
        json={"name": "Asha Rao", "phone": "+919999999999"},
    ).json()["learner"]

    response = admin_client.post(
        f"/api/admin/courses/{course['id']}/batches/{batch_id}/attendance",
        json={"learnerId": learner["id"], "date": "2026-12-12", "mark": "present"},
    )
    assert response.status_code == 400


# --- Demo classes -----------------------------------------------------------


def test_patch_demo_policy(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    path = f"/api/admin/courses/{course['id']}/demo"

    updated = admin_client.patch(path, json={"maxPerLearner": 3, "enabled": False})
    assert updated.status_code == 200, updated.text
    demo = updated.json()["demo"]
    assert demo["maxPerLearner"] == 3
    assert demo["enabled"] is False
    # Untouched fields keep their values.
    assert demo["capacity"] == 25
    assert demo["meetUrl"] == "https://meet.google.com/kflow-demo"


def test_demo_joiner_register_and_decide(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    path = f"/api/admin/courses/{course['id']}/demo/joiners"

    registered = admin_client.post(
        path,
        json={"name": "Riya Sen", "phone": "+918888888888", "source": "WhatsApp demo class", "note": "Asked about EMI"},
    )
    assert registered.status_code == 201, registered.text
    joiner = registered.json()["joiner"]
    assert joiner["status"] == "pending"
    assert joiner["note"] == "Asked about EMI"

    approved = admin_client.post(f"{path}/{joiner['id']}/decision", json={"action": "approve"})
    assert approved.status_code == 200, approved.text
    assert approved.json()["joiner"]["status"] == "approved"

    waitlisted = admin_client.post(f"{path}/{joiner['id']}/decision", json={"action": "waitlist"})
    assert waitlisted.json()["joiner"]["status"] == "waitlisted"

    rejected = admin_client.post(f"{path}/{joiner['id']}/decision", json={"action": "reject"})
    assert rejected.json()["joiner"]["status"] == "rejected"


def test_register_joiner_requires_demo_enabled(admin_client: TestClient) -> None:
    course = create_course(admin_client, demo={**course_payload()["demo"], "enabled": False})

    response = admin_client.post(
        f"/api/admin/courses/{course['id']}/demo/joiners",
        json={"name": "Riya Sen", "phone": "+918888888888"},
    )
    assert response.status_code == 409


def test_demo_per_learner_cap_requires_approval(admin_client: TestClient) -> None:
    course = create_course(
        admin_client, demo={**course_payload()["demo"], "maxPerLearner": 1, "capacity": 5}
    )
    path = f"/api/admin/courses/{course['id']}/demo/joiners"
    joiner = admin_client.post(
        path, json={"name": "Riya Sen", "phone": "+918888888888"}
    ).json()["joiner"]

    # Simulate an earlier demo class on a different day.
    with admin_client.app.state.session_factory() as db:
        row = db.get(DemoJoiner, joiner["id"])
        row.history = [{"date": "2026-12-01", "attended": True}]
        db.commit()

    blocked = admin_client.post(f"{path}/{joiner['id']}/decision", json={"action": "mark_attended"})
    assert blocked.status_code == 409

    # Approving overrides the cap, then attendance is recorded.
    assert admin_client.post(f"{path}/{joiner['id']}/decision", json={"action": "approve"}).status_code == 200
    marked = admin_client.post(f"{path}/{joiner['id']}/decision", json={"action": "mark_attended"})
    assert marked.status_code == 200, marked.text
    assert len(marked.json()["joiner"]["history"]) == 2


# --- Contacts ---------------------------------------------------------------


def test_contacts_create_search_and_detail(admin_client: TestClient) -> None:
    created = admin_client.post(
        "/api/admin/contacts",
        json={"name": "Asha Rao", "phone": "+919999999999", "email": "asha@example.com", "source": "order"},
    )
    assert created.status_code == 201, created.text
    contact = created.json()["contact"]
    assert contact["source"] == "order"
    assert contact["enrollments"] == []

    duplicate = admin_client.post(
        "/api/admin/contacts", json={"name": "Someone", "phone": "+919999999999"}
    )
    assert duplicate.status_code == 409

    found = admin_client.get("/api/admin/contacts", params={"search": "asha"})
    assert found.json()["total"] == 1

    missing = admin_client.get("/api/admin/contacts", params={"search": "nobody"})
    assert missing.json() == {"ok": True, "contacts": [], "total": 0, "limit": 50, "offset": 0}

    detail = admin_client.get(f"/api/admin/contacts/{contact['id']}")
    assert detail.status_code == 200
    assert detail.json()["contact"]["phone"] == "+919999999999"
