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


def test_search_only_returns_live_courses_with_plain_text_summary(admin_client: TestClient) -> None:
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
    result = body["result"]
    assert result.startswith(f"{live['id']} — Spoken English for Interviews")
    assert "Mode: Online" in result
    assert "Level: Beginner" in result
    assert "Price: ₹2999" in result
    assert "Duration: 6 weeks" in result
    assert "Seats: 30/30 seats left" in result
    assert "Next batch: 2026-12-15" in result
    assert "Practice spoken English for job interviews." in result
    assert "Free demo available: yes" in result
    assert draft["id"] not in result
    assert "meet.google.com" not in result
    assert "Course-syllabus.pdf" not in result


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
    ).json()["result"]
    assert ranked.index(language["id"]) < ranked.index(tech["id"])

    # Mode is a hard filter.
    online = admin_client.post(
        "/api/tools/courses/search",
        json={"mode": "online"},
        headers=headers,
    ).json()["result"]
    assert language["id"] in online
    assert tech["id"] not in online

    empty = admin_client.post(
        "/api/tools/courses/search",
        json={"query": "kubernetes", "mode": "Online"},
        headers=headers,
    ).json()["result"]
    assert empty.startswith('No live courses match "kubernetes"')
    assert "waitlist" in empty


def test_get_course_sections_are_compact_and_hide_meet_urls(admin_client: TestClient) -> None:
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
    overview_text = overview.json()["result"]
    assert overview_text.startswith(f"{course['id']} — Applied AI Workflows for Ops Teams")
    assert "Seats: 28/30 seats left" in overview_text
    assert "Next batch: 2026-12-15" in overview_text
    assert "Free demo available: yes" in overview_text
    assert "meet.google.com" not in overview_text

    batches = admin_client.post(
        "/api/tools/courses/get",
        json={"courseId": course["id"], "section": "batches"},
        headers=headers,
    ).json()["result"]
    assert "Next batch: 2026-12-15" in batches
    assert "Evening Cohort (enrolling)" in batches
    assert f"Batch ID: {batch_id}" in batches
    assert "2026-12-15 to 2027-01-26" in batches
    assert "Mon, Wed, Fri at 19:30" in batches
    assert "28/30 seats left" in batches
    assert "meet.google.com" not in batches

    syllabus = admin_client.post(
        "/api/tools/courses/get",
        json={"courseId": course["id"], "section": "syllabus"},
        headers=headers,
    ).json()["result"]
    assert "1. Foundations & setup — Core concepts and environment walkthrough." in syllabus
    assert "meet.google.com" not in syllabus

    demo = admin_client.post(
        "/api/tools/courses/get",
        json={"courseId": course["id"], "section": "demo"},
        headers=headers,
    ).json()["result"]
    assert "Demo class: available" in demo
    assert "Capacity: 25 | Seats left: 25/25" in demo
    assert "meet.google.com" not in demo

    full = admin_client.post(
        "/api/tools/courses/get",
        json={"courseId": course["id"], "section": "all"},
        headers=headers,
    ).json()["result"]
    assert "Overview:" in full
    assert "Batches:" in full
    assert "Syllabus:" in full
    assert "Demo class:" in full
    assert "Course-syllabus.pdf" not in full
    assert "meet.google.com" not in full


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
