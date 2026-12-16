from __future__ import annotations

import pytest
from kflow_db import (
    Base,
    Contact,
    ContactTag,
    Course,
    Tag,
    create_engine_from_url,
    create_session_factory,
)
from sqlalchemy.exc import IntegrityError


def test_tags_and_contact_tags_round_trip() -> None:
    engine = create_engine_from_url("sqlite://")
    Base.metadata.create_all(engine)
    Session = create_session_factory(engine)

    with Session() as db:
        contact = Contact(name="Asha Rao", phone="+919999999999")
        course = Course(title="Go", category="Tech", mode="Online", price=100)
        db.add_all([contact, course])
        db.flush()

        tag = Tag(
            slug="enrolled-crs-01",
            name="Enrolled: Go",
            type="enrollment",
        )
        db.add(tag)
        db.flush()
        assignment = ContactTag(
            contact_id=contact.id,
            tag_id=tag.id,
            source_type="enrollment",
            source_id="enr-1",
        )
        db.add(assignment)
        db.commit()

        stored = db.get(Tag, tag.id)
        assert stored is not None
        assert stored.org_id == 1
        assert stored.kipps_tag_id is None
        stored_contact = db.get(Contact, contact.id)
        assert stored_contact is not None
        assert stored_contact.kipps_contact_id is None
        assert stored_contact.kipps_synced_at is None
        assert stored_contact.tag_assignments[0].tag.slug == "enrolled-crs-01"

        db.add(Tag(slug="enrolled-crs-01", name="Duplicate", type="manual"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        db.add(
            ContactTag(
                contact_id=contact.id,
                tag_id=tag.id,
                source_type="enrollment",
                source_id="enr-1",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    engine.dispose()


def test_contact_kipps_id_is_unique_when_present() -> None:
    engine = create_engine_from_url("sqlite://")
    Base.metadata.create_all(engine)
    Session = create_session_factory(engine)

    with Session() as db:
        db.add(Contact(name="A", phone="1", kipps_contact_id="k-1"))
        db.add(Contact(name="B", phone="2", kipps_contact_id="k-1"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    engine.dispose()
