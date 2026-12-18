from __future__ import annotations

from fastapi.testclient import TestClient

from kflow_api.services.api_keys import generate_api_key
from tests.course_fixtures import create_course


def api_key_headers(client: TestClient) -> dict[str, str]:
    with client.app.state.session_factory() as db:
        _, raw_token = generate_api_key(db, name="Kipps agent", created_by=None)
    return {"Authorization": f"Bearer {raw_token}"}


def test_waitlist_tool_requires_api_key(client: TestClient) -> None:
    response = client.post("/api/tools/waitlist", json={"topic": "Kubernetes"})
    assert response.status_code == 401


def test_anonymous_demand_creates_topic_without_waitlist(admin_client: TestClient) -> None:
    headers = api_key_headers(admin_client)
    response = admin_client.post(
        "/api/tools/waitlist", json={"topic": "Kubernetes for developers"}, headers=headers
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["action"] == "created"
    assert body["asks"] == 1
    assert body["askCount"] == 1
    assert body["interestLevel"] == "casual"
    assert body["waitlistCount"] == 0
    assert body["addedToWaitlist"] is False

    again = admin_client.post(
        "/api/tools/waitlist", json={"topic": "Kubernetes for developers"}, headers=headers
    ).json()
    assert again["demandId"] == body["demandId"]
    assert again["asks"] == 2
    assert again["waitlistCount"] == 0


def test_identified_demand_repeat_increments_ask_count_and_merges_details(
    admin_client: TestClient,
) -> None:
    headers = api_key_headers(admin_client)
    created_contact = admin_client.post(
        "/api/admin/contacts",
        json={"name": "Kabir Mehta", "phone": "+919500000001", "email": "kabir@example.com"},
    )
    assert created_contact.status_code == 201, created_contact.text
    payload = {
        "topic": "Kubernetes for developers",
        "phone": "+919500000001",
        "preferredMode": "Online",
        "interestLevel": "warm",
        "conversationId": "conv-1",
    }
    first = admin_client.post("/api/tools/waitlist", json=payload, headers=headers).json()
    assert first["action"] == "created"
    assert first["asks"] == 1
    assert first["askCount"] == 1
    assert first["interestLevel"] == "warm"
    assert first["waitlistCount"] == 1

    second = admin_client.post(
        "/api/tools/waitlist",
        json={
            **payload,
            "topic": "I want to learn k8s from scratch",
            "preferredMode": "Remote live",
            "budgetMax": 12000,
            "interestLevel": "high",
            "conversationId": "conv-2",
        },
        headers=headers,
    ).json()
    assert second["demandId"] == first["demandId"]
    assert second["action"] == "updated"
    assert second["asks"] == 2
    assert second["askCount"] == 2
    assert second["interestLevel"] == "high"
    assert second["waitlistCount"] == 1

    # A new session from the same phone bumps frequency again and never
    # downgrades interest; the repeated wording is saved too.
    third = admin_client.post(
        "/api/tools/waitlist",
        json={
            "topic": "Any Kubernetes course?",
            "phone": "+919500000001",
            "interestLevel": "casual",
            "conversationId": "conv-3",
        },
        headers=headers,
    ).json()
    assert third["demandId"] == first["demandId"]
    assert third["asks"] == 3
    assert third["askCount"] == 3
    assert third["interestLevel"] == "high"
    assert third["waitlistCount"] == 1

    listing = admin_client.get("/api/admin/demand").json()
    row = listing["demand"][0]
    assert row["asks"] == 3
    assert row["format"] == "Remote live"
    assert row["budgetMax"] == 12000
    # Name/email come from the contacts table, not the tool payload.
    assert row["waitlist"][0]["learnerName"] == "Kabir Mehta"
    assert row["waitlist"][0]["email"] == "kabir@example.com"
    assert row["waitlist"][0]["askCount"] == 3
    assert row["waitlist"][0]["interestLevel"] == "high"
    assert row["waitlist"][0]["askedTopic"] == "Any Kubernetes course?"
    assert len(row["waitlist"]) == 1


def test_waitlist_uses_conversation_phone_automatically(admin_client: TestClient) -> None:
    headers = {
        **api_key_headers(admin_client),
        "X-Phone-Number": "+919500000010",
    }
    payload = {"topic": "System design for senior engineers", "interestLevel": "high"}
    first = admin_client.post("/api/tools/waitlist", json=payload, headers=headers).json()
    assert first["waitlistCount"] == 1
    assert first["askCount"] == 1
    assert first["interestLevel"] == "high"

    second = admin_client.post("/api/tools/waitlist", json=payload, headers=headers).json()
    assert second["demandId"] == first["demandId"]
    assert second["askCount"] == 2
    assert second["asks"] == 2
    assert second["waitlistCount"] == 1

    listing = admin_client.get("/api/admin/demand").json()
    entry = listing["demand"][0]["waitlist"][0]
    assert entry["phone"] == "+919500000010"
    assert entry["askCount"] == 2
    assert entry["interestLevel"] == "high"


def test_fuzzy_keyword_merges_into_existing_topic(admin_client: TestClient) -> None:
    headers = api_key_headers(admin_client)
    first = admin_client.post(
        "/api/tools/waitlist",
        json={"topic": "Kubernetes for developers", "phone": "+919500000002"},
        headers=headers,
    ).json()
    second = admin_client.post(
        "/api/tools/waitlist",
        json={"topic": "I want to learn k8s from scratch", "phone": "+919500000003"},
        headers=headers,
    ).json()
    assert second["demandId"] == first["demandId"]
    assert second["asks"] == 2
    assert second["waitlistCount"] == 2


def test_live_course_match_returns_course_and_skips_demand(admin_client: TestClient) -> None:
    create_course(admin_client, publish=True, title="Kubernetes for developers")
    headers = api_key_headers(admin_client)
    response = admin_client.post(
        "/api/tools/waitlist", json={"topic": "Kubernetes"}, headers=headers
    ).json()
    assert response["action"] == "matched_course"
    assert response["matchedCourse"]["title"] == "Kubernetes for developers"
    assert response["demandId"] is None
    assert response["askCount"] == 0
    assert admin_client.get("/api/admin/demand").json()["demand"] == []


def test_draft_course_links_to_demand(admin_client: TestClient) -> None:
    draft = create_course(admin_client, title="Rust async and systems")
    headers = api_key_headers(admin_client)
    body = admin_client.post(
        "/api/tools/waitlist",
        json={"topic": "Rust async systems", "phone": "+919500000004"},
        headers=headers,
    ).json()
    assert body["status"] == "building"
    assert body["matchedCourse"]["id"] == draft["id"]


def test_course_lifecycle_updates_linked_demand(admin_client: TestClient) -> None:
    headers = api_key_headers(admin_client)
    body = admin_client.post(
        "/api/tools/waitlist",
        json={"topic": "System design for senior engineers", "phone": "+919500000006"},
        headers=headers,
    ).json()

    draft = create_course(
        admin_client, title="System Design Cohort", demandId=body["demandId"]
    )
    row = admin_client.get("/api/admin/demand").json()["demand"][0]
    assert row["status"] == "building"
    assert row["linkedCourseId"] == draft["id"]

    published = admin_client.post(f"/api/admin/courses/{draft['id']}/publish")
    assert published.status_code == 200, published.text
    row = admin_client.get("/api/admin/demand").json()["demand"][0]
    assert row["status"] == "live"
    assert row["linkedCourseId"] == draft["id"]

    deleted = admin_client.delete(f"/api/admin/courses/{draft['id']}")
    assert deleted.status_code == 200, deleted.text
    row = admin_client.get("/api/admin/demand").json()["demand"][0]
    assert row["status"] == "considering"
    assert row["linkedCourseId"] is None


def test_course_from_missing_demand_is_rejected(admin_client: TestClient) -> None:
    response = admin_client.post(
        "/api/admin/courses",
        json={
            "title": "Ghost Course",
            "category": "Tech",
            "mode": "Online",
            "demandId": "missing-demand",
        },
    )
    assert response.status_code == 404


def test_admin_can_list_and_update_demand_status(admin_client: TestClient) -> None:
    headers = api_key_headers(admin_client)
    body = admin_client.post(
        "/api/tools/waitlist",
        json={"topic": "Spoken English", "phone": "+919500000005", "budgetMax": 5000},
        headers=headers,
    ).json()
    listing = admin_client.get("/api/admin/demand").json()
    assert listing["summary"]["totalTopics"] == 1
    assert listing["summary"]["totalWaitlist"] == 1
    assert listing["summary"]["potentialRevenue"] == 5000
    assert listing["summary"]["byStatus"]["detected"] == 1
    assert len(listing["summary"]["daily"]) == 14
    assert listing["summary"]["daily"][-1]["asks"] == 1
    row = listing["demand"][0]
    assert len(row["spark"]) == 7
    assert row["spark"][-1] == 1

    patched = admin_client.patch(
        f"/api/admin/demand/{body['demandId']}", json={"status": "live"}
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["status"] == "live"

    bad = admin_client.patch(
        f"/api/admin/demand/{body['demandId']}", json={"status": "nope"}
    )
    assert bad.status_code == 400

    removed = admin_client.delete(f"/api/admin/demand/{body['demandId']}")
    assert removed.status_code == 200, removed.text
    assert admin_client.get("/api/admin/demand").json()["demand"] == []
