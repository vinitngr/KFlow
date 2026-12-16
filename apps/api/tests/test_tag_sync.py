from __future__ import annotations

from kflow_api.services import tag_sync, tags
from kflow_db import Contact, Tag
from tests.kipps_fake import FakeKipps, make_kipps, config_for_sync_tests, session_for_sync_tests


def test_push_creates_missing_kipps_contact_and_ensures_tag() -> None:
    engine, Session = session_for_sync_tests()
    fake = FakeKipps()
    with Session() as db:
        contact = Contact(name="Asha Rao", phone="+919876543210", email="asha@example.com")
        db.add(contact)
        db.commit()
        tag = tags.create_tag(db, slug="Enrolled: CRS-01", name="Enrolled: Go", type="enrollment")
        tags.assign_tag(
            db, contact_id=contact.id, tag_id=tag.id,
            source_type="enrollment", source_id="enr-1",
        )
        db.commit()

        assert tag_sync.push_contact_tags(
            db, config_for_sync_tests(), contact.id, client=make_kipps(fake)
        )
        db.refresh(contact)
        db.refresh(tag)
        assert contact.kipps_contact_id in fake.contacts
        assert contact.kipps_synced_at is not None
        assert tag.kipps_tag_id in fake.tags
        assert fake.tags[tag.kipps_tag_id]["name"] == "enrolled-crs-01"
        assert fake.tag_names(contact.kipps_contact_id) == ["enrolled-crs-01"]
        remote = fake.contacts[contact.kipps_contact_id]
        assert remote["source"] == "MANUAL"
        assert remote["email"] == "asha@example.com"
        assert remote["first_name"] == "Asha"
    engine.dispose()


def test_push_preserves_foreign_tags_and_drops_unassigned_local_tag() -> None:
    engine, Session = session_for_sync_tests()
    fake = FakeKipps()
    refund = fake.add_tag("refund", "kt-refund")
    fake.add_tag("external-vip", "kt-external")
    remote = fake.add_contact(
        "+919876543210", first_name="Asha", tag_names=["refund", "external-vip"]
    )
    with Session() as db:
        contact = Contact(name="Asha Rao", phone="+919876543210")
        db.add(contact)
        db.commit()
        local_refund = tags.create_tag(db, slug="Refund Requested", name="Refund")
        # Rename the slug to match the Kipps tag name directly.
        local_refund.slug = "refund"
        enrollment_tag = tags.create_tag(
            db, slug="enrolled-crs-01", name="Enrolled: Go", type="enrollment"
        )
        db.commit()
        tags.assign_tag(
            db, contact_id=contact.id, tag_id=enrollment_tag.id,
            source_type="enrollment", source_id="enr-1",
        )
        db.commit()

        assert tag_sync.push_contact_tags(
            db, config_for_sync_tests(), contact.id, client=make_kipps(fake)
        )
        db.refresh(local_refund)
        db.refresh(contact)
        assert local_refund.kipps_tag_id == refund["id"]
        assert contact.kipps_contact_id == remote["id"]
        assert fake.tag_names(remote["id"]) == ["external-vip", "enrolled-crs-01"]
    engine.dispose()


def test_assign_and_remove_contact_tag_writes_and_removes_on_both_sides() -> None:
    engine, Session = session_for_sync_tests()
    fake = FakeKipps()
    kipps = make_kipps(fake)
    config = config_for_sync_tests()
    with Session() as db:
        contact = Contact(name="Asha Rao", phone="+919876543210")
        db.add(contact)
        db.commit()
        tag = tags.create_tag(db, slug="vip", name="VIP")

        assignment = tag_sync.assign_contact_tag(
            db, config, contact_id=contact.id, tag_id=tag.id, client=kipps
        )
        assert assignment.source_type == "manual"
        db.refresh(contact)
        assert contact.kipps_contact_id is not None
        assert fake.tag_names(contact.kipps_contact_id) == ["vip"]
        assert len(fake.tags) == 1

        assert tag_sync.remove_contact_tag(
            db, config, contact_id=contact.id, tag_id=tag.id, client=kipps
        ) is True
        assert fake.tag_names(contact.kipps_contact_id) == []
        assert tags.contact_tags_for(db, contact.id) == []
        # Contact-side assignment is mirrored; the tag definition stays.
        assert len(fake.tags) == 1
    engine.dispose()


def test_create_and_delete_tag_writes_and_deletes_on_both_sides() -> None:
    engine, Session = session_for_sync_tests()
    fake = FakeKipps()
    existing = fake.add_tag("refund", "kt-refund")
    kipps = make_kipps(fake)
    config = config_for_sync_tests()
    with Session() as db:
        # Local create matches an existing Kipps tag by slug and learns its id.
        refund = tag_sync.create_tag(
            db, config, slug="refund", name="Refund", client=kipps
        )
        db.refresh(refund)
        assert refund.kipps_tag_id == existing["id"]
        assert len([t for t in fake.tags.values() if t["name"] == "refund"]) == 1

        tag = tag_sync.create_tag(
            db, config, slug="VIP Learner", name="VIP Learner", client=kipps
        )
        db.refresh(tag)
        assert tag.kipps_tag_id in fake.tags
        assert fake.tags[tag.kipps_tag_id]["name"] == "vip-learner"

        assert tag_sync.delete_tag(db, config, tag_id=tag.id, client=kipps) is True
        assert db.get(Tag, tag.id) is None
        assert tag.kipps_tag_id not in fake.tags
        assert db.get(Tag, refund.id) is not None
    engine.dispose()


def test_mirror_failures_stay_local_and_do_not_raise() -> None:
    engine, Session = session_for_sync_tests()
    fake = FakeKipps()
    fake.fail_transport = True
    kipps = make_kipps(fake)
    config = config_for_sync_tests()
    with Session() as db:
        contact = Contact(name="Asha Rao", phone="+919876543210")
        db.add(contact)
        db.commit()

        tag = tag_sync.create_tag(db, config, slug="vip", name="VIP", client=kipps)
        assert tag.kipps_tag_id is None
        assignment = tag_sync.assign_contact_tag(
            db, config, contact_id=contact.id, tag_id=tag.id, client=kipps
        )
        assert assignment.tag_id == tag.id
        assert [item.slug for item in tags.contact_tags_for(db, contact.id)] == ["vip"]
        db.refresh(contact)
        assert contact.kipps_contact_id is None
    engine.dispose()
