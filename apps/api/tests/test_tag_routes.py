from __future__ import annotations

from fastapi.testclient import TestClient
from kflow_api.services import contact_sync, tag_sync, tags as tag_service
from kflow_db import Contact, Tag
from tests.course_fixtures import course_payload, create_course, login_as_member
from tests.kipps_fake import FakeKipps, config_for_sync_tests, make_kipps


def _configure_kipps(client: TestClient, fake: FakeKipps, monkeypatch) -> None:
    client.app.state.settings = config_for_sync_tests()
    kipps = make_kipps(fake)

    def resolve(config, existing=None):
        if existing is not None:
            return existing
        if config is None or not config.kipps_contact_sync_enabled or not config.kipps_api_token.strip():
            return None
        return kipps

    monkeypatch.setattr(tag_sync, "resolve_client", resolve)
    monkeypatch.setattr(contact_sync, "resolve_client", resolve)


def test_tag_crud_and_contact_assign_remove(admin_client: TestClient) -> None:
    contact = admin_client.post(
        "/api/admin/contacts",
        json={"name": "Asha Rao", "phone": "+919999999999"},
    ).json()["contact"]

    created = admin_client.post("/api/admin/tags", json={"name": "VIP Learner"})
    assert created.status_code == 201, created.text
    tag = created.json()["tag"]
    assert tag["slug"] == "vip-learner"
    assert tag["name"] == "VIP Learner"
    assert tag["type"] == "manual"
    assert tag["kippsTagId"] is None

    duplicate = admin_client.post("/api/admin/tags", json={"name": "vip learner"})
    assert duplicate.status_code == 409

    listing = admin_client.get("/api/admin/tags")
    assert listing.status_code == 200
    assert [item["id"] for item in listing.json()["tags"]] == [tag["id"]]

    assigned = admin_client.post(
        f"/api/admin/contacts/{contact['id']}/tags", json={"tagId": tag["id"]}
    )
    assert assigned.status_code == 201, assigned.text
    assert [item["id"] for item in assigned.json()["contact"]["tags"]] == [tag["id"]]

    detail = admin_client.get(f"/api/admin/contacts/{contact['id']}")
    assert [item["slug"] for item in detail.json()["contact"]["tags"]] == ["vip-learner"]
    assert detail.json()["contact"]["kippsContactId"] is None
    assert detail.json()["contact"]["kippsSyncedAt"] is None

    removed = admin_client.delete(
        f"/api/admin/contacts/{contact['id']}/tags/{tag['id']}"
    )
    assert removed.status_code == 200, removed.text
    assert removed.json()["contact"]["tags"] == []

    missing_assignment = admin_client.delete(
        f"/api/admin/contacts/{contact['id']}/tags/{tag['id']}"
    )
    assert missing_assignment.status_code == 404

    deleted = admin_client.delete(f"/api/admin/tags/{tag['id']}")
    assert deleted.status_code == 200
    assert deleted.json()["removedId"] == tag["id"]
    assert admin_client.get("/api/admin/tags").json()["tags"] == []
    assert admin_client.delete(f"/api/admin/tags/{tag['id']}").status_code == 404


def test_derived_tags_follow_their_source_record(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    learner = admin_client.post(
        f"/api/admin/courses/{course['id']}/learners",
        json={
            "name": "Asha Rao",
            "phone": "+919999999999",
            "batchId": course["batches"][0]["id"],
        },
    ).json()["learner"]
    contact = admin_client.get("/api/admin/contacts").json()["contacts"][0]
    tags = admin_client.get("/api/admin/tags").json()["tags"]
    assert [(tag["slug"], tag["type"]) for tag in tags] == [
        (f"batch-{course['id'].lower()}-b1", "enrollment"),
        ("enrolled", "enrollment"),
        (f"enrolled-{course['id'].lower()}", "enrollment"),
    ]
    enrollment_tag = next(
        tag for tag in tags if tag["slug"] == f"enrolled-{course['id'].lower()}"
    )

    assert admin_client.delete(f"/api/admin/tags/{enrollment_tag['id']}").status_code == 409
    assign_derived = admin_client.post(
        f"/api/admin/contacts/{contact['id']}/tags",
        json={"tagId": enrollment_tag["id"]},
    )
    assert assign_derived.status_code == 409
    assert (
        admin_client.delete(
            f"/api/admin/contacts/{contact['id']}/tags/{enrollment_tag['id']}"
        ).status_code
        == 409
    )

    # The source lifecycle still removes it: dropping the learner clears the tag.
    assert admin_client.post(f"/api/admin/enrollments/{learner['id']}/drop").status_code == 200
    assert admin_client.get(f"/api/admin/contacts/{contact['id']}").json()["contact"]["tags"] == []


def test_batch_change_swaps_batch_tag_and_keeps_enrolled(admin_client: TestClient) -> None:
    base_batch = course_payload()["batches"][0]
    course = create_course(
        admin_client,
        publish=True,
        batches=[
            base_batch,
            {**base_batch, "name": "Weekend Cohort"},
        ],
    )
    first_batch, second_batch = course["batches"][0]["id"], course["batches"][1]["id"]
    learner = admin_client.post(
        f"/api/admin/courses/{course['id']}/learners",
        json={"name": "Asha Rao", "phone": "+919999999999", "batchId": first_batch},
    ).json()["learner"]

    moved = admin_client.patch(
        f"/api/admin/courses/{course['id']}/learners/{learner['id']}/batch",
        json={"batchId": second_batch},
    )
    assert moved.status_code == 200, moved.text
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == "+919999999999").one()
        assert [tag.slug for tag in tag_service.contact_tags_for(db, contact.id)] == [
            f"batch-{second_batch.lower()}",
            "enrolled",
            f"enrolled-{course['id'].lower()}",
        ]

    cleared = admin_client.patch(
        f"/api/admin/courses/{course['id']}/learners/{learner['id']}/batch",
        json={"batchId": None},
    )
    assert cleared.status_code == 200, cleared.text
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == "+919999999999").one()
        assert [tag.slug for tag in tag_service.contact_tags_for(db, contact.id)] == [
            "enrolled",
            f"enrolled-{course['id'].lower()}",
        ]

    assert admin_client.post(f"/api/admin/enrollments/{learner['id']}/drop").status_code == 200
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == "+919999999999").one()
        assert tag_service.contact_tags_for(db, contact.id) == []


def test_enrollment_and_batch_tag_changes_mirror_to_kipps(
    admin_client: TestClient, monkeypatch
) -> None:
    fake = FakeKipps()
    _configure_kipps(admin_client, fake, monkeypatch)
    base_batch = course_payload()["batches"][0]
    course = create_course(
        admin_client,
        publish=True,
        batches=[base_batch, {**base_batch, "name": "Weekend Cohort"}],
    )
    first_batch, second_batch = course["batches"][0]["id"], course["batches"][1]["id"]
    learner = admin_client.post(
        f"/api/admin/courses/{course['id']}/learners",
        json={"name": "Asha Rao", "phone": "+919999999999", "batchId": first_batch},
    ).json()["learner"]
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == "+919999999999").one()
        remote_id = contact.kipps_contact_id
    assert remote_id in fake.contacts
    assert set(fake.tag_names(remote_id)) == {
        f"batch-{first_batch.lower()}",
        "enrolled",
        f"enrolled-{course['id'].lower()}",
    }

    moved = admin_client.patch(
        f"/api/admin/courses/{course['id']}/learners/{learner['id']}/batch",
        json={"batchId": second_batch},
    )
    assert moved.status_code == 200, moved.text
    assert set(fake.tag_names(remote_id)) == {
        f"batch-{second_batch.lower()}",
        "enrolled",
        f"enrolled-{course['id'].lower()}",
    }

    assert admin_client.post(f"/api/admin/enrollments/{learner['id']}/drop").status_code == 200
    assert fake.tag_names(remote_id) == []


def test_member_can_read_tags_but_not_mutate(
    admin_client: TestClient, client: TestClient
) -> None:
    tag = admin_client.post("/api/admin/tags", json={"name": "VIP"}).json()["tag"]
    login_as_member(admin_client, client)

    assert client.get("/api/admin/tags").status_code == 200
    assert client.get("/api/admin/contacts").status_code == 200
    assert client.post("/api/admin/tags", json={"name": "Other"}).status_code == 403
    assert client.delete(f"/api/admin/tags/{tag['id']}").status_code == 403
    assert client.post("/api/admin/contacts/sync").status_code == 403
    assert client.post(f"/api/admin/contacts/{tag['id']}/sync").status_code == 403


def test_tag_and_contact_changes_mirror_to_kipps(
    admin_client: TestClient, monkeypatch
) -> None:
    fake = FakeKipps()
    _configure_kipps(admin_client, fake, monkeypatch)
    contact = admin_client.post(
        "/api/admin/contacts",
        json={"name": "Asha Rao", "phone": "+919999999999"},
    ).json()["contact"]

    created = admin_client.post("/api/admin/tags", json={"name": "VIP Learner"})
    assert created.status_code == 201, created.text
    tag = created.json()["tag"]
    assert tag["kippsTagId"] in fake.tags
    assert fake.tags[tag["kippsTagId"]]["name"] == "vip-learner"

    assigned = admin_client.post(
        f"/api/admin/contacts/{contact['id']}/tags", json={"tagId": tag["id"]}
    )
    assert assigned.status_code == 201, assigned.text
    synced = assigned.json()["contact"]
    assert synced["kippsContactId"] in fake.contacts
    assert synced["kippsSyncedAt"] is not None
    assert fake.tag_names(synced["kippsContactId"]) == ["vip-learner"]

    removed = admin_client.delete(
        f"/api/admin/contacts/{contact['id']}/tags/{tag['id']}"
    )
    assert removed.status_code == 200, removed.text
    assert fake.tag_names(synced["kippsContactId"]) == []

    deleted = admin_client.delete(f"/api/admin/tags/{tag['id']}")
    assert deleted.status_code == 200
    assert tag["kippsTagId"] not in fake.tags


def test_sync_endpoint_pulls_and_pushes_contacts(
    admin_client: TestClient, monkeypatch
) -> None:
    fake = FakeKipps()
    fake.add_contact("919000000001", first_name="Vinit", tag_names=["chat"])
    _configure_kipps(admin_client, fake, monkeypatch)
    local = admin_client.post(
        "/api/admin/contacts",
        json={"name": "Local Only", "phone": "+919000000000"},
    ).json()["contact"]

    response = admin_client.post("/api/admin/contacts/sync")
    assert response.status_code == 200, response.text
    summary = response.json()["summary"]
    assert summary == {
        "pulled": {"created": 1, "updated": 0, "tagsImported": 1},
        "pushed": 2,
        "failed": 0,
        "skipped": False,
    }
    assert len(fake.contacts) == 2
    detail = admin_client.get(f"/api/admin/contacts/{local['id']}").json()["contact"]
    assert detail["kippsContactId"] in fake.contacts
    assert [tag["slug"] for tag in detail["tags"]] == []


def test_sync_one_contact_endpoint_syncs_catalog_and_contact(
    admin_client: TestClient, monkeypatch
) -> None:
    contact = admin_client.post(
        "/api/admin/contacts",
        json={"name": "Asha Rao", "phone": "+919000000001"},
    ).json()["contact"]
    local_tag = admin_client.post("/api/admin/tags", json={"name": "VIP"}).json()["tag"]
    assert admin_client.post(
        f"/api/admin/contacts/{contact['id']}/tags",
        json={"tagId": local_tag["id"]},
    ).status_code == 201

    fake = FakeKipps()
    escalate = fake.add_tag("Escalate", "kt-escalate")
    remote = fake.add_contact(
        "919000000001", first_name="Asha", tag_names=["Escalate"]
    )
    _configure_kipps(admin_client, fake, monkeypatch)

    response = admin_client.post(f"/api/admin/contacts/{contact['id']}/sync")
    assert response.status_code == 200, response.text
    summary = response.json()["summary"]
    assert summary["pulled"] == {"created": 0, "updated": 1, "tagsImported": 1}
    assert summary["pushed"] == 1
    assert summary["failed"] == 0
    assert set(fake.tag_names(remote["id"])) == {"Escalate", "vip"}
    assert sum(1 for tag in fake.tags.values() if tag["name"].casefold() == "escalate") == 1
    assert fake.tags[escalate["id"]]["name"] == "Escalate"
    detail = admin_client.get(f"/api/admin/contacts/{contact['id']}").json()["contact"]
    assert detail["kippsContactId"] == remote["id"]
    assert {tag["slug"] for tag in detail["tags"]} == {"escalate", "vip"}

    missing = admin_client.post("/api/admin/contacts/does-not-exist/sync")
    assert missing.status_code == 404


def test_sync_endpoint_skips_when_disabled_and_handles_kipps_errors(
    admin_client: TestClient, monkeypatch
) -> None:
    disabled = admin_client.post("/api/admin/contacts/sync")
    assert disabled.status_code == 200
    assert disabled.json()["summary"]["skipped"] is True

    fake = FakeKipps()
    fake.fail_transport = True
    _configure_kipps(admin_client, fake, monkeypatch)
    failed = admin_client.post("/api/admin/contacts/sync")
    assert failed.status_code == 502
    assert failed.json()["error"]["code"] == "UPSTREAM_ERROR"
    assert "test-key" not in failed.text


def test_deleting_course_removes_its_tag_locally_and_in_kipps(
    admin_client: TestClient, monkeypatch
) -> None:
    fake = FakeKipps()
    _configure_kipps(admin_client, fake, monkeypatch)
    course = create_course(admin_client, publish=True)
    admin_client.post(
        f"/api/admin/courses/{course['id']}/learners",
        json={
            "name": "Asha Rao",
            "phone": "+919999999999",
            "batchId": course["batches"][0]["id"],
        },
    )
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == "+919999999999").one()
        course_tag = next(
            tag for tag in db.query(Tag).all() if tag.slug == f"enrolled-{course['id'].lower()}"
        )
        batch_tag = next(
            tag
            for tag in db.query(Tag).all()
            if tag.slug == f"batch-{course['batches'][0]['id'].lower()}"
        )
        kipps_contact_id = contact.kipps_contact_id
        course_tag_id = course_tag.kipps_tag_id
        batch_tag_id = batch_tag.kipps_tag_id
    assert kipps_contact_id in fake.contacts
    assert course_tag_id in fake.tags
    assert batch_tag_id in fake.tags
    assert set(fake.tag_names(kipps_contact_id)) == {
        f"batch-{course['batches'][0]['id'].lower()}",
        "enrolled",
        f"enrolled-{course['id'].lower()}",
    }

    deleted = admin_client.delete(f"/api/admin/courses/{course['id']}")
    assert deleted.status_code == 200, deleted.text
    with admin_client.app.state.session_factory() as db:
        assert [tag.slug for tag in db.query(Tag).all()] == ["enrolled"]
    assert course_tag_id not in fake.tags
    assert batch_tag_id not in fake.tags
    assert fake.tag_names(kipps_contact_id) == []
