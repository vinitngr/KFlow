from __future__ import annotations

from fastapi.testclient import TestClient
from kflow_api.services import contact_sync, demand as demand_service, tag_sync
from kflow_db import Contact, ContactTag, DemandEntry, DemandTopic, Tag
from tests.kipps_fake import (
    FakeKipps,
    config_for_sync_tests,
    make_kipps,
)


def _api_key_headers(client: TestClient) -> dict[str, str]:
    from kflow_api.services.api_keys import generate_api_key

    with client.app.state.session_factory() as db:
        _, raw_token = generate_api_key(db, name="Kipps agent", created_by=None)
    return {"Authorization": f"Bearer {raw_token}"}


def test_waitlist_capture_assigns_demand_wishlist_tag(admin_client: TestClient) -> None:
    headers = _api_key_headers(admin_client)
    response = admin_client.post(
        "/api/tools/waitlist",
        json={"topic": "Kubernetes for developers", "phone": "+91 9500000001"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    demand_id = response.json()["demandId"]

    listing = admin_client.get("/api/admin/demand").json()
    entry_id = listing["demand"][0]["waitlist"][0]["id"]
    contact_id = listing["demand"][0]["waitlist"][0]["contactId"]
    detail = admin_client.get(f"/api/admin/contacts/{contact_id}").json()["contact"]
    assert detail["phone"] == "+919500000001"
    assert [(tag["slug"], tag["name"], tag["type"]) for tag in detail["tags"]] == [
        (
            f"demand-{demand_id.lower()}",
            "Demand: Kubernetes for developers",
            "wishlist",
        )
    ]
    with admin_client.app.state.session_factory() as db:
        assignment = db.query(ContactTag).one()
        assert assignment.source_type == "wishlist"
        assert assignment.source_id == entry_id

    renamed = admin_client.patch(
        f"/api/admin/demand/{demand_id}",
        json={"topic": "Kubernetes for platform teams"},
    )
    assert renamed.status_code == 200, renamed.text
    updated = admin_client.get(f"/api/admin/contacts/{contact_id}").json()["contact"]
    assert updated["tags"][0]["name"] == "Demand: Kubernetes for platform teams"

    removed = admin_client.delete(f"/api/admin/demand/{demand_id}")
    assert removed.status_code == 200, removed.text
    assert admin_client.get("/api/admin/tags").json()["tags"] == []
    assert admin_client.get(f"/api/admin/contacts/{contact_id}").json()["contact"]["tags"] == []


def test_backfill_demand_tags_attaches_existing_entries(admin_client: TestClient) -> None:
    with admin_client.app.state.session_factory() as db:
        contact = Contact(name="Lead 1223", phone="+919820011223", source="waitlist")
        topic = DemandTopic(
            topic="Excel & Power BI",
            normalized_key="excel-power-bi",
            keywords=["excel", "power", "bi"],
        )
        db.add_all([contact, topic])
        db.flush()
        db.add(
            DemandEntry(
                topic_id=topic.id,
                contact_id=contact.id,
                phone="+919820011223",
            )
        )
        db.commit()
        assert demand_service.backfill_demand_tags(db) == 1
        assert demand_service.backfill_demand_tags(db) == 0
        tag = db.query(Tag).one()
        assert (tag.slug, tag.name, tag.type) == (
            f"demand-{topic.id.lower()}",
            "Demand: Excel & Power BI",
            "wishlist",
        )
        assert [item.tag.slug for item in contact.tag_assignments] == [tag.slug]


def test_demand_capture_pushes_wishlist_tag_to_kipps(
    admin_client: TestClient, monkeypatch
) -> None:
    fake = FakeKipps()
    admin_client.app.state.settings = config_for_sync_tests()
    kipps = make_kipps(fake)

    def resolve(config, existing=None):
        if existing is not None:
            return existing
        if (
            config is None
            or not config.kipps_contact_sync_enabled
            or not config.kipps_api_token.strip()
        ):
            return None
        return kipps

    monkeypatch.setattr(tag_sync, "resolve_client", resolve)
    monkeypatch.setattr(contact_sync, "resolve_client", resolve)

    response = admin_client.post(
        "/api/tools/waitlist",
        json={"topic": "Rust async", "phone": "9500000002"},
        headers=_api_key_headers(admin_client),
    )
    assert response.status_code == 200, response.text
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).one()
        tag = db.query(Tag).one()
        assert contact.kipps_contact_id in fake.contacts
        assert tag.kipps_tag_id in fake.tags
        assert fake.tags[tag.kipps_tag_id]["name"] == tag.slug
        assert fake.tag_names(contact.kipps_contact_id) == [tag.slug]
