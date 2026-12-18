from kflow_api.services.activity import ActorRef, event_out, list_events, record_activity
from kflow_db import Base, create_engine_from_url, create_session_factory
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


def test_activity_is_atomic_with_business_transaction():
    engine = create_engine_from_url("sqlite://")
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    with factory() as db:
        record_activity(db, type="course.created", summary="Rolled back")
        db.rollback()
        assert list_events(db)[1] == 0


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
