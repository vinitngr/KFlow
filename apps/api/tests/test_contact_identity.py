from __future__ import annotations

from fastapi.testclient import TestClient
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.contacts import ContactCreateRequest
from kflow_api.services import contacts, tags
from kflow_db import (
    Base,
    Contact,
    Course,
    DemandEntry,
    DemandTopic,
    Enrollment,
    Order,
    create_engine_from_url,
    create_session_factory,
)


def _session():
    engine = create_engine_from_url("sqlite://")
    Base.metadata.create_all(engine)
    return engine, create_session_factory(engine)


def test_contact_lookup_and_unique_use_normalized_phone() -> None:
    engine, Session = _session()
    with Session() as db:
        contact = contacts.create_contact(
            db, ContactCreateRequest(name="Vinit Nagar", phone="+91 9000000001")
        )
        assert contact.phone == "+919000000001"
        assert contacts.find_contact_by_phone(db, "919000000001").id == contact.id
        assert contacts.find_contact_by_phone(db, "+919000000001").id == contact.id
        try:
            contacts.create_contact(
                db, ContactCreateRequest(name="Duplicate", phone="+919000000001")
            )
        except ApiError as exc:
            assert exc.status_code == 409
        else:
            raise AssertionError("duplicate normalized phone must conflict")
    engine.dispose()


def test_repair_contacts_merges_by_phone_and_keeps_relations() -> None:
    engine, Session = _session()
    with Session() as db:
        duplicate = Contact(name="Vinit", phone="+91 9000000001", source="order")
        primary = Contact(
            name="Vinit Nagar",
            phone="+919000000001",
            email="vinit@example.com",
            source="waitlist",
            kipps_contact_id="kipps-1",
        )
        lead = Contact(name="+919820011223", phone="+919820011223", source="waitlist")
        course = Course(
            id="CRS-01",
            title="Go",
            category="Tech",
            mode="Online",
            status="Live",
        )
        db.add_all([duplicate, primary, lead, course])
        db.flush()
        db.add(
            Enrollment(
                contact_id=duplicate.id,
                course_id="CRS-01",
                status="active",
                source="manual",
            )
        )
        db.add(
            Order(
                id="ORD-1",
                contact_id=duplicate.id,
                course_id="CRS-01",
                amount=100,
                status="paid",
            )
        )
        topic = DemandTopic(
            topic="Kubernetes",
            normalized_key="kubernetes",
            keywords=["kubernetes"],
        )
        db.add(topic)
        db.flush()
        db.add(
            DemandEntry(
                topic_id=topic.id,
                contact_id=duplicate.id,
                phone="+91 9000000001",
            )
        )
        tag = tags.create_tag(db, slug="enrolled-crs-01", name="Enrolled", type="enrollment")
        tags.assign_tag(
            db,
            contact_id=primary.id,
            tag_id=tag.id,
            source_type="enrollment",
            source_id="e-1",
        )
        db.commit()

        summary = contacts.repair_contacts(db)
        assert summary.merged == 1
        assert summary.renamed == 1
        assert db.get(Contact, duplicate.id) is None
        db.refresh(primary)
        db.refresh(lead)
        assert primary.phone == "+919000000001"
        assert primary.name == "Vinit Nagar"
        assert primary.kipps_contact_id == "kipps-1"
        assert lead.name == "Lead 1223"
        assert db.get(Order, "ORD-1").contact_id == primary.id
        assert db.query(Enrollment).one().contact_id == primary.id
        assert db.query(DemandEntry).one().contact_id == primary.id
        assert [item.slug for item in tags.contact_tags_for(db, primary.id)] == [
            "enrolled-crs-01"
        ]
    engine.dispose()


def test_admin_contact_create_rejects_same_phone_in_other_format(
    admin_client: TestClient,
) -> None:
    created = admin_client.post(
        "/api/admin/contacts",
        json={"name": "Vinit Nagar", "phone": "+91 9000000001"},
    )
    assert created.status_code == 201, created.text
    assert created.json()["contact"]["phone"] == "+919000000001"
    duplicate = admin_client.post(
        "/api/admin/contacts",
        json={"name": "Vinit", "phone": "919000000001"},
    )
    assert duplicate.status_code == 409
