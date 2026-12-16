from __future__ import annotations

from fastapi.testclient import TestClient

from tests.course_fixtures import course_payload, create_course, login_as_member

# --- Auth ------------------------------------------------------------------


def test_course_routes_require_a_session(client: TestClient) -> None:
    assert client.get("/api/admin/courses").status_code == 401
    assert client.post("/api/admin/courses", json=course_payload()).status_code == 401


def test_member_can_read_but_not_mutate_courses(
    admin_client: TestClient, client: TestClient
) -> None:
    create_course(admin_client)
    login_as_member(admin_client, client)

    assert client.get("/api/admin/courses").status_code == 200
    assert client.post("/api/admin/courses", json=course_payload()).status_code == 403
    assert client.delete("/api/admin/courses/CRS-01").status_code == 403


# --- Create / list / detail -------------------------------------------------


def test_create_course_builds_the_whole_aggregate(admin_client: TestClient) -> None:
    course = create_course(admin_client)

    assert course["id"] == "CRS-01"
    assert course["status"] == "Draft"
    assert course["cat"] == "Tech"
    assert course["durationWeeks"] == 6
    # Batch ids are readable and scoped to the course.
    assert course["batches"][0]["id"] == "CRS-01-B1"
    assert course["batches"][0]["schedule"]["days"] == [1, 3, 5]
    assert course["batches"][0]["mentor"] == "Aarav Mehta"
    # Syllabus is ordered from zero.
    assert course["syllabus"][0]["order"] == 0
    assert course["syllabus"][0]["title"] == "Foundations & setup"
    # Demo policy and asset metadata are stored on the course.
    assert course["demo"]["enabled"] is True
    assert course["demo"]["maxPerLearner"] == 1
    assert course["files"][0]["name"] == "Course-syllabus.pdf"
    assert course["learners"] == []


def test_create_course_with_publish_flag_goes_live(admin_client: TestClient) -> None:
    assert create_course(admin_client, publish=True)["status"] == "Live"


def test_second_course_gets_the_next_id(admin_client: TestClient) -> None:
    create_course(admin_client)
    assert create_course(admin_client)["id"] == "CRS-02"


def test_list_then_detail(admin_client: TestClient) -> None:
    created = create_course(admin_client, publish=True)

    listing = admin_client.get("/api/admin/courses")
    assert listing.status_code == 200
    courses = listing.json()["courses"]
    assert [item["id"] for item in courses] == [created["id"]]
    # List responses skip the per-learner join.
    assert courses[0]["learners"] == []
    assert courses[0]["batches"][0]["id"] == "CRS-01-B1"

    detail = admin_client.get(f"/api/admin/courses/{created['id']}")
    assert detail.status_code == 200
    assert detail.json()["course"]["id"] == created["id"]


def test_unknown_course_is_a_typed_404(admin_client: TestClient) -> None:
    response = admin_client.get("/api/admin/courses/CRS-99")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


# --- Publish ----------------------------------------------------------------


def test_publish_transitions_and_is_idempotent(admin_client: TestClient) -> None:
    course = create_course(admin_client)
    assert course["status"] == "Draft"

    first = admin_client.post(f"/api/admin/courses/{course['id']}/publish")
    assert first.status_code == 200
    assert first.json()["course"]["status"] == "Live"

    second = admin_client.post(f"/api/admin/courses/{course['id']}/publish")
    assert second.status_code == 200
    assert second.json()["course"]["status"] == "Live"


def test_delete_course_cascades_but_keeps_the_contact(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    learner = admin_client.post(
        f"/api/admin/courses/{course['id']}/learners",
        json={"name": "Asha Rao", "phone": "+919999999999", "batchId": batch_id},
    ).json()["learner"]
    assert (
        admin_client.post(
            f"/api/admin/courses/{course['id']}/batches/{batch_id}/attendance",
            json={"learnerId": learner["id"], "date": "2026-12-12", "mark": "present"},
        ).status_code
        == 200
    )

    removed = admin_client.delete(f"/api/admin/courses/{course['id']}")
    assert removed.status_code == 200, removed.text
    assert removed.json()["removedId"] == course["id"]
    assert admin_client.get(f"/api/admin/courses/{course['id']}").status_code == 404
    # The person is workspace data: deleting a course must not delete a contact.
    contacts = admin_client.get("/api/admin/contacts", params={"search": "9999999999"})
    assert contacts.json()["total"] == 1
    assert contacts.json()["contacts"][0]["enrollments"] == []


# --- Batches and holidays ---------------------------------------------------


def test_add_and_patch_a_batch(admin_client: TestClient) -> None:
    course = create_course(admin_client)
    path = f"/api/admin/courses/{course['id']}"

    added = admin_client.post(
        f"{path}/batches",
        json={
            "name": "Weekend Cohort",
            "capacity": 20,
            "mentor": "Noor Khan",
            "schedule": {
                "startDate": "2027-01-02",
                "endDate": "2027-02-13",
                "days": [0, 6],
                "startTime": "11:00",
                "durationMinutes": 90,
                "timezone": "Asia/Kolkata",
                "holidays": [],
            },
        },
    )
    assert added.status_code == 201, added.text
    batch = added.json()["batch"]
    assert batch["id"] == "CRS-01-B2"
    assert batch["status"] == "enrolling"

    patched = admin_client.patch(f"{path}/batches/{batch['id']}", json={"capacity": 24, "status": "active"})
    assert patched.status_code == 200, patched.text
    assert patched.json()["batch"]["capacity"] == 24
    assert patched.json()["batch"]["status"] == "active"


def test_holidays_add_and_remove(admin_client: TestClient) -> None:
    course = create_course(admin_client)
    batch_id = course["batches"][0]["id"]
    path = f"/api/admin/courses/{course['id']}/batches/{batch_id}"

    added = admin_client.post(f"{path}/holidays", json={"date": "2026-12-25", "label": "Christmas"})
    assert added.status_code == 201, added.text
    assert added.json()["batch"]["schedule"]["holidays"] == [
        {"date": "2026-12-25", "label": "Christmas"}
    ]

    duplicate = admin_client.post(f"{path}/holidays", json={"date": "2026-12-25", "label": "Again"})
    assert duplicate.status_code == 409

    removed = admin_client.delete(f"{path}/holidays/2026-12-25")
    assert removed.status_code == 200
    assert removed.json()["batch"]["schedule"]["holidays"] == []

    missing = admin_client.delete(f"{path}/holidays/2026-12-25")
    assert missing.status_code == 404


def test_batch_must_belong_to_the_course(admin_client: TestClient) -> None:
    first = create_course(admin_client)
    second = create_course(admin_client)

    response = admin_client.patch(
        f"/api/admin/courses/{first['id']}/batches/{second['batches'][0]['id']}",
        json={"capacity": 10},
    )
    assert response.status_code == 404


# --- Syllabus and assets ----------------------------------------------------


def test_syllabus_append_and_delete_reindexes(admin_client: TestClient) -> None:
    course = create_course(admin_client)
    path = f"/api/admin/courses/{course['id']}/syllabus"

    appended = admin_client.post(
        path,
        json={"title": "Automation", "summary": "Flows", "topics": ["Triggers"], "sessions": 3, "status": "draft"},
    )
    assert appended.status_code == 201, appended.text
    modules = appended.json()["modules"]
    assert [module["order"] for module in modules] == [0, 1]
    assert modules[1]["title"] == "Automation"

    deleted = admin_client.delete(f"{path}/{modules[0]['id']}")
    assert deleted.status_code == 200
    remaining = deleted.json()["modules"]
    assert len(remaining) == 1
    assert remaining[0]["order"] == 0
    assert remaining[0]["title"] == "Automation"


def test_asset_add_and_delete(admin_client: TestClient) -> None:
    course = create_course(admin_client)
    path = f"/api/admin/courses/{course['id']}/files"

    added = admin_client.post(
        path,
        json={
            "name": "notes.pdf",
            "kind": "Notes",
            "description": "Week 2 worksheet on joins",
            "size": "1.2 MB",
        },
    )
    assert added.status_code == 201, added.text
    asset = added.json()["asset"]
    assert asset["name"] == "notes.pdf"
    assert asset["description"] == "Week 2 worksheet on joins"
    # Nothing is indexed yet.
    assert asset["chunks"] == 0
    assert asset["status"] == "pending"

    removed = admin_client.delete(f"{path}/{asset['id']}")
    assert removed.status_code == 200
    assert removed.json()["removedId"] == asset["id"]

    detail = admin_client.get(f"/api/admin/courses/{course['id']}")
    names = [item["name"] for item in detail.json()["course"]["files"]]
    assert "notes.pdf" not in names


# --- Course settings & banner ----------------------------------------------


def test_patch_course_metadata_and_clear_optional_fields(admin_client: TestClient) -> None:
    course = create_course(admin_client)
    path = f"/api/admin/courses/{course['id']}"

    patched = admin_client.patch(
        path,
        json={
            "title": "Updated title",
            "category": "Non-tech",
            "mode": "Online",
            "level": "Advanced",
            "language": "English",
            "instructor": "Noor Khan",
            "description": "Fresh description",
            "tags": ["Live cohort", " Updated "],
            "price": 4999,
            "seats": 40,
            "durationWeeks": 8,
        },
    )
    assert patched.status_code == 200, patched.text
    updated = patched.json()["course"]
    assert updated["title"] == "Updated title"
    assert updated["cat"] == "Non-tech"
    assert updated["mode"] == "Online"
    assert updated["level"] == "Advanced"
    assert updated["language"] == "English"
    assert updated["instructor"] == "Noor Khan"
    assert updated["description"] == "Fresh description"
    assert updated["tags"] == ["Live cohort", "Updated"]
    assert updated["price"] == 4999
    assert updated["seats"] == 40
    assert updated["durationWeeks"] == 8

    # Only sent fields change; nullable fields can be explicitly cleared.
    cleared = admin_client.patch(path, json={"level": None, "instructor": ""})
    assert cleared.status_code == 200, cleared.text
    after = cleared.json()["course"]
    assert after["level"] is None
    assert after["instructor"] is None
    assert after["title"] == "Updated title"
    assert after["price"] == 4999


def test_course_patch_requires_admin_and_existing_course(admin_client: TestClient, client: TestClient) -> None:
    course = create_course(admin_client)
    assert admin_client.patch("/api/admin/courses/CRS-99", json={"price": 100}).status_code == 404

    login_as_member(admin_client, client)
    assert client.patch(f"/api/admin/courses/{course['id']}", json={"price": 100}).status_code == 403


def test_upload_and_remove_course_banner(admin_client: TestClient, client: TestClient) -> None:
    course = create_course(admin_client)
    path = f"/api/admin/courses/{course['id']}/banner"
    png = b"\x89PNG\r\n\x1a\nfake-png-bytes"

    uploaded = admin_client.post(path, files={"banner": ("cover.png", png, "image/png")})
    assert uploaded.status_code == 200, uploaded.text
    assert uploaded.json()["course"]["bannerUrl"] == f"/api/courses/{course['id']}/banner"

    public = admin_client.get(f"/api/courses/{course['id']}/banner")
    assert public.status_code == 200
    assert public.content == png
    assert public.headers["content-type"] == "image/png"

    removed = admin_client.delete(path)
    assert removed.status_code == 200, removed.text
    assert removed.json()["course"]["bannerUrl"] is None
    assert admin_client.get(f"/api/courses/{course['id']}/banner").status_code == 404

    # Removing a missing banner is idempotent; members cannot mutate.
    assert admin_client.delete(path).status_code == 200
    login_as_member(admin_client, client)
    assert client.delete(path).status_code == 403
