from __future__ import annotations

from fastapi.testclient import TestClient

from kflow_api.services.api_keys import generate_api_key
from tests.course_fixtures import create_course


def api_key_headers(client: TestClient) -> dict[str, str]:
    with client.app.state.session_factory() as db:
        _, raw_token = generate_api_key(db, name="Kipps agent", created_by=None)
    return {"Authorization": f"Bearer {raw_token}"}


def test_course_tools_require_an_api_key(client: TestClient) -> None:
    assert client.post("/api/tools/courses/search", json={}).status_code == 401
    assert client.post("/api/tools/courses/get", json={"courseId": "CRS-01"}).status_code == 401


def test_course_tools_reject_an_unknown_key(client: TestClient) -> None:
    response = client.post(
        "/api/tools/courses/search",
        json={},
        headers={"Authorization": "Bearer nope"},
    )
    assert response.status_code == 401


def test_search_only_returns_live_courses_as_structured_json(admin_client: TestClient) -> None:
    draft = create_course(
        admin_client,
        title="Spoken English Draft",
        category="Language",
        mode="Online",
    )
    live = create_course(
        admin_client,
        publish=True,
        title="Spoken English for Interviews",
        category="Language",
        mode="Online",
        level="Beginner",
        description="Practice spoken English for job interviews.",
        tags=["english", "interview"],
    )
    headers = api_key_headers(admin_client)

    response = admin_client.post(
        "/api/tools/courses/search",
        json={"query": "english for interviews"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is True
    assert body["message"] is None
    assert [course["id"] for course in body["courses"]] == [live["id"]]
    course = body["courses"][0]
    assert course["id"] == live["id"]
    assert course["title"] == "Spoken English for Interviews"
    assert course["mode"] == "Online"
    assert course["level"] == "Beginner"
    assert course["price"] == 2999
    assert course["currency"] == "INR"
    assert course["durationWeeks"] == 6
    assert course["seatsLeft"] == 30
    assert course["seatsTotal"] == 30
    assert course["nextBatchStart"] == "2026-12-15"
    assert course["demoAvailable"] is True
    assert course["description"] == "Practice spoken English for job interviews."
    assert draft["id"] not in response.text
    assert "meet.google.com" not in response.text
    assert "Course-syllabus.pdf" not in response.text


def test_search_ranks_with_soft_hints_and_filters_mode(admin_client: TestClient) -> None:
    tech = create_course(
        admin_client,
        publish=True,
        title="Python Automation",
        category="Tech",
        mode="Offline",
        level="Intermediate",
    )
    language = create_course(
        admin_client,
        publish=True,
        title="Spoken English",
        category="Language",
        mode="Online",
        level="Beginner",
    )
    headers = api_key_headers(admin_client)

    # No query: level/category are soft ranking hints, not filters.
    ranked = admin_client.post(
        "/api/tools/courses/search",
        json={"category": "Language"},
        headers=headers,
    ).json()
    ranked_ids = [course["id"] for course in ranked["courses"]]
    assert ranked_ids.index(language["id"]) < ranked_ids.index(tech["id"])

    # Mode is a hard filter.
    online = admin_client.post(
        "/api/tools/courses/search",
        json={"mode": "online"},
        headers=headers,
    ).json()
    online_ids = [course["id"] for course in online["courses"]]
    assert language["id"] in online_ids
    assert tech["id"] not in online_ids

    empty = admin_client.post(
        "/api/tools/courses/search",
        json={"query": "kubernetes", "mode": "Online"},
        headers=headers,
    ).json()
    assert empty["ok"] is True
    assert empty["courses"] == []
    assert empty["message"].startswith('No live courses match "kubernetes"')
    assert "waitlist" in empty["message"]


def test_get_course_sections_are_structured_and_hide_meet_urls(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    for phone in ("+919999999991", "+919999999992"):
        response = admin_client.post(
            f"/api/admin/courses/{course['id']}/learners",
            json={"name": "Learner", "phone": phone, "batchId": batch_id},
        )
        assert response.status_code == 201, response.text

    headers = api_key_headers(admin_client)

    overview = admin_client.post(
        "/api/tools/courses/get",
        json={"courseId": course["id"]},
        headers=headers,
    )
    assert overview.status_code == 200, overview.text
    overview_body = overview.json()
    assert overview_body["courseId"] == course["id"]
    assert overview_body["title"] == "Applied AI Workflows for Ops Teams"
    assert overview_body["section"] == "overview"
    over = overview_body["overview"]
    assert over["seatsLeft"] == 28
    assert over["seatsTotal"] == 30
    assert over["nextBatchStart"] == "2026-12-15"
    assert over["demoAvailable"] is True
    assert overview_body["nextBatchStart"] == "2026-12-15"
    assert overview_body["batches"] is None
    assert "meet.google.com" not in overview.text

    batches_response = admin_client.post(
        "/api/tools/courses/get",
        json={"courseId": course["id"], "section": "batches"},
        headers=headers,
    )
    batches = batches_response.json()
    assert batches["nextBatchStart"] == "2026-12-15"
    assert batches["overview"] is None
    batch = batches["batches"][0]
    assert batch["id"] == batch_id
    assert batch["name"] == "Evening Cohort"
    assert batch["status"] == "enrolling"
    assert batch["capacity"] == 30
    assert batch["seatsLeft"] == 28
    assert batch["startDate"] == "2026-12-15"
    assert batch["endDate"] == "2027-01-26"
    assert batch["days"] == [1, 3, 5]
    assert batch["startTime"] == "19:30"
    assert batch["durationMinutes"] == 75
    assert batch["timezone"] == "Asia/Kolkata"
    assert "meet.google.com" not in batches_response.text

    syllabus_response = admin_client.post(
        "/api/tools/courses/get",
        json={"courseId": course["id"], "section": "syllabus"},
        headers=headers,
    )
    syllabus = syllabus_response.json()
    module = syllabus["syllabus"][0]
    assert module["order"] == 0
    assert module["title"] == "Foundations & setup"
    assert module["summary"] == "Core concepts and environment walkthrough."
    assert "meet.google.com" not in syllabus_response.text

    demo_response = admin_client.post(
        "/api/tools/courses/get",
        json={"courseId": course["id"], "section": "demo"},
        headers=headers,
    )
    demo = demo_response.json()
    assert demo["demo"]["enabled"] is True
    assert demo["demo"]["capacity"] == 25
    assert demo["demo"]["seatsLeft"] == 25
    assert "meet.google.com" not in demo_response.text

    full_response = admin_client.post(
        "/api/tools/courses/get",
        json={"courseId": course["id"], "section": "all"},
        headers=headers,
    )
    full = full_response.json()
    assert full["section"] == "all"
    assert full["overview"] is not None
    assert full["batches"]
    assert full["syllabus"]
    assert full["demo"] is not None
    assert "Course-syllabus.pdf" not in full_response.text
    assert "meet.google.com" not in full_response.text


def test_course_tool_never_returns_a_draft(admin_client: TestClient) -> None:
    course = create_course(admin_client)
    headers = api_key_headers(admin_client)

    response = admin_client.post(
        "/api/tools/courses/get",
        json={"courseId": course["id"]},
        headers=headers,
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_tools_docs_include_course_lookups(client: TestClient) -> None:
    spec = client.get("/api/tools/openapi.json")
    assert spec.status_code == 200
    paths = spec.json()["paths"]
    assert "/api/tools/courses/search" in paths
    assert "/api/tools/courses/get" in paths
    assert "/api/tools/courses" not in paths
    assert "/api/tools/courses/{course_id}" not in paths
    assert "/api/admin/courses" not in paths
