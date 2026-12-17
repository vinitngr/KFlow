from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from kflow_api.plugins.errors import ApiError
from kflow_api.services import tags
from kflow_db import (
    Base,
    Contact,
    ContactTag,
    Course,
    CourseBatch,
    Enrollment,
    Order,
    Tag,
    create_engine_from_url,
    create_session_factory,
)
from tests.course_fixtures import create_course


def _session():
    engine = create_engine_from_url("sqlite://")
    Base.metadata.create_all(engine)
    return engine, create_session_factory(engine)


def test_tag_service_assigns_and_removes_by_source() -> None:
    engine, Session = _session()
    with Session() as db:
        contact = Contact(name="Asha", phone="+919999999999")
        db.add(contact)
        db.commit()

        tag = tags.ensure_tag(db, slug="Enrolled: CRS-01", name="Enrolled: Go", type="enrollment")
        db.commit()
        assert tag.slug == "enrolled-crs-01"

        first = tags.assign_tag(
            db, contact_id=contact.id, tag_id=tag.id,
            source_type="enrollment", source_id="enr-1",
        )
        again = tags.assign_tag(
            db, contact_id=contact.id, tag_id=tag.id,
            source_type="enrollment", source_id="enr-1",
        )
        tags.assign_tag(
            db, contact_id=contact.id, tag_id=tag.id,
            source_type="enrollment", source_id="enr-2",
        )
        db.commit()
        assert first.id == again.id
        assert db.query(ContactTag).count() == 2
        assert [item.slug for item in tags.contact_tags_for(db, contact.id)] == ["enrolled-crs-01"]

        assert tags.remove_assignment(db, source_type="enrollment", source_id="enr-1") == 1
        db.commit()
        # The other enrollment's assignment survives.
        assert [item.slug for item in tags.contact_tags_for(db, contact.id)] == ["enrolled-crs-01"]
        assert db.query(ContactTag).count() == 1
        assert tags.remove_assignment(db, source_type="enrollment", source_id="enr-1") == 0

        assert tags.remove_contact_tag(
            db, contact_id=contact.id, tag_id=tag.id,
            source_type="enrollment", source_id="enr-2",
        ) is True
        db.commit()
        assert tags.contact_tags_for(db, contact.id) == []
    engine.dispose()


def test_tag_service_create_duplicate_and_delete_cascades_assignments() -> None:
    engine, Session = _session()
    with Session() as db:
        contact = Contact(name="Asha", phone="+919999999999")
        db.add(contact)
        db.commit()

        tag = tags.create_tag(db, slug="VIP Learner", name="VIP Learner")
        assert tag.slug == "vip-learner"
        tags.assign_tag(
            db, contact_id=contact.id, tag_id=tag.id,
            source_type="manual", source_id="",
        )
        db.commit()

        with pytest.raises(ApiError) as caught:
            tags.create_tag(db, slug="vip learner", name="Other")
        assert caught.value.status_code == 409
        db.rollback()

        tags.delete_tag(db, tag)
        assert db.get(Tag, tag.id) is None
        assert db.query(ContactTag).count() == 0
        assert db.get(Contact, contact.id) is not None
    engine.dispose()


def test_enrollment_hook_assigns_active_and_removes_dropped() -> None:
    engine, Session = _session()
    with Session() as db:
        contact = Contact(name="Asha", phone="+919999999999")
        course = Course(id="CRS-01", title="Go", category="Tech", mode="Online")
        batch_one = CourseBatch(
            id="CRS-01-B1", course_id="CRS-01", name="Evening Cohort", capacity=20
        )
        batch_two = CourseBatch(
            id="CRS-01-B2", course_id="CRS-01", name="Weekend Cohort", capacity=20
        )
        db.add_all([contact, course, batch_one, batch_two])
        db.flush()
        enrollment = Enrollment(
            contact_id=contact.id,
            course_id=course.id,
            batch_id=batch_one.id,
            status="active",
            source="manual",
        )
        db.add(enrollment)
        db.flush()

        tags.on_enrollment_changed(db, enrollment)
        db.commit()
        stored = tags.contact_tags_for(db, contact.id)
        assert [(tag.slug, tag.name, tag.type) for tag in stored] == [
            ("batch-crs-01-b1", "Batch: Go — Evening Cohort", "enrollment"),
            ("enrolled", "Enrolled", "enrollment"),
            ("enrolled-crs-01", "Enrolled: Go", "enrollment"),
        ]

        # Moving batch replaces that enrollment's batch tag and nothing else.
        enrollment.batch_id = batch_two.id
        tags.on_enrollment_changed(db, enrollment)
        db.commit()
        assert [tag.slug for tag in tags.contact_tags_for(db, contact.id)] == [
            "batch-crs-01-b2",
            "enrolled",
            "enrolled-crs-01",
        ]

        # Clearing the batch drops the batch tag; the contact stays enrolled.
        enrollment.batch_id = None
        tags.on_enrollment_changed(db, enrollment)
        db.commit()
        assert [tag.slug for tag in tags.contact_tags_for(db, contact.id)] == [
            "enrolled",
            "enrolled-crs-01",
        ]

        enrollment.status = "dropped"
        tags.on_enrollment_changed(db, enrollment)
        db.commit()
        assert tags.contact_tags_for(db, contact.id) == []

        enrollment.status = "active"
        tags.on_enrollment_changed(db, enrollment)
        db.commit()
        assert [tag.slug for tag in tags.contact_tags_for(db, contact.id)] == [
            "enrolled",
            "enrolled-crs-01",
        ]
    engine.dispose()


def test_unpaid_order_tag_coexists_with_enrollment_and_clears_on_paid_or_cancel() -> None:
    engine, Session = _session()
    with Session() as db:
        contact = Contact(name="Asha", phone="+919999999999")
        course = Course(id="CRS-01", title="Go", category="Tech", mode="Online")
        db.add_all([contact, course])
        db.flush()
        enrollment = Enrollment(
            contact_id=contact.id,
            course_id=course.id,
            status="active",
            source="order",
        )
        first = Order(
            id="ORD-00000001",
            contact_id=contact.id,
            course_id=course.id,
            enrollment_id=enrollment.id,
            status="pending",
            amount=2999,
        )
        db.add_all([enrollment, first])
        db.flush()
        tags.on_enrollment_changed(db, enrollment)
        tags.on_order_changed(db, first)
        db.commit()

        stored = tags.contact_tags_for(db, contact.id)
        assert [(tag.slug, tag.name, tag.type) for tag in stored] == [
            ("enrolled", "Enrolled", "enrollment"),
            ("enrolled-crs-01", "Enrolled: Go", "enrollment"),
            ("unpaid-crs-01", "Unpaid: Go", "payment"),
        ]

        # A failed attempt is still unpaid; a second unpaid order in the same
        # course keeps the tag when the first order is paid, then clearing the
        # last unpaid order drops it while enrollment tags stay.
        second = Order(
            id="ORD-00000002",
            contact_id=contact.id,
            course_id=course.id,
            status="failed",
            amount=2999,
        )
        db.add(second)
        db.flush()
        tags.on_order_changed(db, second)
        first.status = "paid"
        tags.on_order_changed(db, first)
        db.commit()
        assert [tag.slug for tag in tags.contact_tags_for(db, contact.id)] == [
            "enrolled",
            "enrolled-crs-01",
            "unpaid-crs-01",
        ]

        second.status = "cancelled"
        tags.on_order_changed(db, second)
        tags.sync_course_tag_name(db, course)
        db.commit()
        assert [tag.slug for tag in tags.contact_tags_for(db, contact.id)] == [
            "enrolled",
            "enrolled-crs-01",
        ]

        course.title = "Go Pro"
        third = Order(
            id="ORD-00000003",
            contact_id=contact.id,
            course_id=course.id,
            status="pending",
            amount=2999,
        )
        db.add(third)
        db.flush()
        tags.on_order_changed(db, third)
        tags.sync_course_tag_name(db, course)
        db.commit()
        tag = tags.unpaid_tag_for_course(db, course.id)
        assert tag is not None
        assert (tag.slug, tag.name, tag.type) == (
            "unpaid-crs-01",
            "Unpaid: Go Pro",
            "payment",
        )
        assert tags.backfill_order_tags(db) == 0
    engine.dispose()


def test_enroll_and_drop_via_admin_api_auto_tag_contact(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    batch_id = course["batches"][0]["id"]
    path = f"/api/admin/courses/{course['id']}/learners"
    learner = admin_client.post(
        path,
        json={"name": "Asha Rao", "phone": "+919999999999", "batchId": batch_id},
    ).json()["learner"]

    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == "+919999999999").one()
        assigned = tags.contact_tags_for(db, contact.id)
        assert [(tag.slug, tag.type) for tag in assigned] == [
            (f"batch-{course['id'].lower()}-b1", "enrollment"),
            ("enrolled", "enrollment"),
            (f"enrolled-{course['id'].lower()}", "enrollment"),
        ]
        assignments = db.query(ContactTag).all()
        assert {assignment.source_type for assignment in assignments} == {"enrollment"}
        assert {assignment.source_id for assignment in assignments} == {learner["id"]}

    dropped = admin_client.post(f"/api/admin/enrollments/{learner['id']}/drop")
    assert dropped.status_code == 200, dropped.text
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == "+919999999999").one()
        assert tags.contact_tags_for(db, contact.id) == []


def test_drop_keeps_tag_from_another_course_enrollment(admin_client: TestClient) -> None:
    first = create_course(admin_client, publish=True)
    second = create_course(admin_client, publish=True)
    phone = "+918888888888"
    first_learner = admin_client.post(
        f"/api/admin/courses/{first['id']}/learners",
        json={
            "name": "Ravi Kumar",
            "phone": phone,
            "batchId": first["batches"][0]["id"],
        },
    ).json()["learner"]
    admin_client.post(
        f"/api/admin/courses/{second['id']}/learners",
        json={
            "name": "Ravi Kumar",
            "phone": phone,
            "batchId": second["batches"][0]["id"],
        },
    )

    assert admin_client.post(f"/api/admin/enrollments/{first_learner['id']}/drop").status_code == 200
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == phone).one()
        assert [tag.slug for tag in tags.contact_tags_for(db, contact.id)] == [
            f"batch-{second['id'].lower()}-b1",
            "enrolled",
            f"enrolled-{second['id'].lower()}",
        ]


def test_deleting_course_removes_enrollment_tag_assignments(admin_client: TestClient) -> None:
    course = create_course(admin_client, publish=True)
    admin_client.post(
        f"/api/admin/courses/{course['id']}/learners",
        json={
            "name": "Asha Rao",
            "phone": "+919999999999",
            "batchId": course["batches"][0]["id"],
        },
    )
    deleted = admin_client.delete(f"/api/admin/courses/{course['id']}")
    assert deleted.status_code == 200, deleted.text
    with admin_client.app.state.session_factory() as db:
        contact = db.query(Contact).filter(Contact.phone == "+919999999999").one()
        assert tags.contact_tags_for(db, contact.id) == []
        assert db.get(Contact, contact.id) is not None
