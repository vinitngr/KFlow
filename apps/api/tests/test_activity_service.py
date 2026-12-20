from datetime import timedelta

from kflow_api.services.activity import ActorRef, event_out, list_events, record_activity
from kflow_api.services.activity_queries import list_actors
from kflow_api.services.api_keys import generate_api_key
from kflow_api.services.auth import hash_token
from kflow_db import Base, Contact, create_engine_from_url, create_session_factory
from fastapi.testclient import TestClient
from tests.course_fixtures import create_course, login_as_member


def test_activity_groups_repeated_updates_and_redacts_secrets():
    engine = create_engine_from_url("sqlite://")
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    teammate = ActorRef(type="team", id="u1", name="Asha", role="Admin")
    with factory() as db:
        record_activity(db, type="course.updated", summary="Course updated", actor=teammate,
                        subject_type="course", subject_id="CRS-01",
                        meta={"changedFields": ["price"],
                              "changes": {"price": {"from": 100, "to": 200}},
                              "apiToken": "must not survive"})
        record_activity(db, type="course.updated", summary="Course updated", actor=teammate,
                        subject_type="course", subject_id="CRS-01",
                        meta={"changedFields": ["price", "seats"],
                              "changes": {"price": {"from": 200, "to": 300},
                                          "seats": {"from": 10, "to": 12}}})
        db.commit()
        rows, total = list_events(db, event_type="course.updated")
        assert total == 1
        event = event_out(rows[0])
        assert event.count == 2
        assert event.meta["changes"]["price"] == {"from": 100, "to": 300}
        assert event.meta["apiToken"] == "[redacted]"
        assert event.actor.type == "team" and event.actor.id == "u1"


def test_activity_actors_dedupe_snapshots_and_keep_latest():
    engine = create_engine_from_url("sqlite://")
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    with factory() as db:
        first = record_activity(
            db, type="auth.login", summary="Signed in",
            actor=ActorRef(type="team", id="u1", name="Old Name", role="Admin"),
        )
        first.last_at = first.last_at - timedelta(minutes=5)
        record_activity(
            db, type="auth.login", summary="Signed in again",
            actor=ActorRef(type="team", id="u1", name="New Name", role="Manager"),
        )
        db.commit()
        actors = list_actors(db)
        assert [(actor.id, actor.name, actor.role) for actor in actors] == [
            ("u1", "New Name", "Manager")
        ]


def test_activity_is_atomic_with_business_transaction():
    engine = create_engine_from_url("sqlite://")
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    with factory() as db:
        record_activity(db, type="course.created", summary="Rolled back")
        db.rollback()
        assert list_events(db)[1] == 0


def test_activity_feed_shows_contact_details_instead_of_contact_id(
    admin_client: TestClient,
):
    with admin_client.app.state.session_factory() as db:
        contact = Contact(
            name="Asha Rao",
            phone="+919999999999",
            email="asha@example.com",
            source="order",
        )
        db.add(contact)
        db.flush()
        record_activity(
            db,
            type="order.created",
            summary="Payment order created",
            subject_type="order",
            subject_id="ORD-01",
            meta={"contactId": contact.id, "amount": 4999, "currency": "INR"},
        )
        db.commit()

    response = admin_client.get("/api/admin/activity", params={"type": "order.created"})

    assert response.status_code == 200, response.text
    event = response.json()["events"][0]
    assert event["meta"]["contact"] == {
        "name": "Asha Rao",
        "phone": "+919999999999",
    }
    assert "contactId" not in event["meta"]


def test_activity_api_requires_admin_and_shows_real_course_events(
    admin_client: TestClient, client: TestClient,
):
    anonymous_client = TestClient(admin_client.app)
    try:
        assert anonymous_client.get("/api/admin/activity").status_code == 401
    finally:
        anonymous_client.close()

    course = create_course(admin_client)
    response = admin_client.get("/api/admin/activity", params={"category": "courses"})
    assert response.status_code == 200, response.text
    events = response.json()["events"]
    created = next(event for event in events
                   if event["type"] == "course.created" and event["subject"]["id"] == course["id"])
    assert created["actor"]["type"] == "team"
    assert created["actor"]["name"] == "Admin"

    actors = admin_client.get("/api/admin/activity/actors")
    assert actors.status_code == 200, actors.text
    assert any(actor["id"] == created["actor"]["id"] for actor in actors.json()["actors"])
    filtered = admin_client.get(
        "/api/admin/activity",
        params={"who": created["actor"]["id"], "q": created["summary"]},
    )
    assert filtered.status_code == 200, filtered.text
    assert any(event["id"] == created["id"] for event in filtered.json()["events"])

    legacy_filter = admin_client.get(
        "/api/admin/activity",
        params={"actorId": created["actor"]["id"], "q": created["summary"]},
    )
    assert legacy_filter.status_code == 200, legacy_filter.text
    assert any(event["id"] == created["id"] for event in legacy_filter.json()["events"])
    login_as_member(admin_client, client)
    assert client.get("/api/admin/activity").status_code == 403


def test_activity_records_login_and_logout(admin_client: TestClient):
    assert admin_client.post("/api/auth/logout").status_code == 200
    with admin_client.app.state.session_factory() as db:
        rows, _ = list_events(db, category="auth")
        assert [row.type for row in rows] == ["auth.logout", "auth.login"]
        assert all(row.actor_type == "team" and row.actor_id for row in rows)


def test_tool_failure_activity_uses_each_authenticated_api_key_actor(
    admin_client: TestClient,
):
    with admin_client.app.state.session_factory() as db:
        first_key, first_token = generate_api_key(
            db, name="Kipps Production", created_by=None
        )
        second_key, second_token = generate_api_key(
            db, name="QA Integration", created_by=None
        )
        first_id = first_key.id
        second_id = second_key.id

    for token in (first_token, second_token):
        response = admin_client.post(
            "/api/tools/courses/get",
            json={"courseId": "missing-course"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 404

    response = admin_client.get("/api/admin/activity", params={"category": "tools"})
    assert response.status_code == 200, response.text
    events = response.json()["events"]
    tool_failures = {
        event["actor"]["id"]: event["actor"]
        for event in events
        if event["type"] == "tool.failed"
    }
    assert tool_failures[first_id]["type"] == "api_key"
    assert tool_failures[first_id]["name"] == "Kipps Production"
    assert tool_failures[second_id]["type"] == "api_key"
    assert tool_failures[second_id]["name"] == "QA Integration"
    assert first_token not in response.text
    assert second_token not in response.text
    assert hash_token(first_token) not in response.text
    assert hash_token(second_token) not in response.text
    assert set(tool_failures) == {first_id, second_id}

    create_course(admin_client)
    courses = admin_client.get(
        "/api/admin/activity", params={"category": "courses"}
    )
    created = next(
        event for event in courses.json()["events"]
        if event["type"] == "course.created"
    )
    assert created["actor"]["type"] == "team"
    assert created["actor"]["name"] == "Admin"
