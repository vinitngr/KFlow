from __future__ import annotations

from fastapi.testclient import TestClient

from kflow_api.services.api_keys import generate_api_key
from tests.course_fixtures import create_course


def api_key_headers(client: TestClient) -> dict[str, str]:
    with client.app.state.session_factory() as db:
        _, raw_token = generate_api_key(db, name="Kipps agent", created_by=None)
    return {"Authorization": f"Bearer {raw_token}"}


def test_course_tools_require_an_api_key(client: TestClient) -> None:
    assert client.get("/api/tools/courses").status_code == 401
    assert client.get("/api/tools/courses/CRS-01").status_code == 401


def test_course_tools_reject_an_unknown_key(client: TestClient) -> None:
    response = client.get("/api/tools/courses", headers={"Authorization": "Bearer nope"})
    assert response.status_code == 401


def test_list_only_returns_live_courses(admin_client: TestClient) -> None:
    draft = create_course(admin_client)
    live = create_course(admin_client, publish=True, title="Live cohort")
    headers = api_key_headers(admin_client)

    response = admin_client.get("/api/tools/courses", headers=headers)
    assert response.status_code == 200, response.text
    courses = response.json()["courses"]
    assert [course["id"] for course in courses] == [live["id"]]
    assert draft["id"] not in [course["id"] for course in courses]
    row = courses[0]
    # The list is a slim browse shape; schedules/syllabus live on get_course.
    assert row["price"] == live["price"]
    assert row["seatsLeft"] == 30
    assert "syllabus" not in row
    assert "files" not in row
    assert "batches" not in row


def test_course_tool_exposes_schedule_seats_and_demo(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    # Two learners in the batch: seats left must be computed, not stored.
    for phone in ("+919999999991", "+919999999992"):
        response = admin_client.post(
            f"/api/admin/courses/{course['id']}/learners",
            json={"name": "Learner", "phone": phone, "batchId": batch_id},
        )
        assert response.status_code == 201, response.text

    headers = api_key_headers(admin_client)
    detail = admin_client.get(f"/api/tools/courses/{course['id']}", headers=headers)
    assert detail.status_code == 200, detail.text
    body = detail.json()["course"]

    batch = body["batches"][0]
    assert batch["capacity"] == 30
    assert batch["enrolled"] == 2
    assert batch["seatsLeft"] == 28
    assert "schedule" not in batch  # tool shape is flat, not nested
    assert batch["days"] == [1, 3, 5]
    assert batch["meetUrl"] == "https://meet.google.com/kflow-b1"

    assert body["demo"]["enabled"] is True
    assert body["demo"]["meetUrl"] == "https://meet.google.com/kflow-demo"
    assert body["syllabus"][0]["title"] == "Foundations & setup"
    assert body["files"][0]["name"] == "Course-syllabus.pdf"
    # No learner PII or dashboard analytics on the agent shape.
    assert "learners" not in body
    assert "enrolled" not in body


def test_course_tool_never_returns_a_draft(admin_client: TestClient) -> None:
    course = create_course(admin_client)
    headers = api_key_headers(admin_client)

    response = admin_client.get(f"/api/tools/courses/{course['id']}", headers=headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_tools_docs_include_course_lookups(client: TestClient) -> None:
    spec = client.get("/api/tools/openapi.json")
    assert spec.status_code == 200
    paths = spec.json()["paths"]
    assert "/api/tools/courses" in paths
    assert "/api/tools/courses/{course_id}" in paths
    assert "/api/admin/courses" not in paths
