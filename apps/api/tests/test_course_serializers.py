from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime

import pytest
from kflow_db import (
    Attendance,
    Base,
    Contact,
    Course,
    CourseAsset,
    CourseBatch,
    CourseSyllabus,
    DemoJoiner,
    Enrollment,
    create_engine_from_url,
    create_session_factory,
)
from sqlalchemy.orm import Session

from kflow_api.services.course_serializers import course_detail_out, course_out
from kflow_api.services.courses import next_batch_id, next_course_id


@pytest.fixture()
def db() -> Iterator[Session]:
    engine = create_engine_from_url("sqlite://")
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    with factory() as session:
        yield session


def _seed_course(db: Session, course_id: str = "CRS-01") -> Course:
    """One fully-populated course: batch, module, asset, demo joiner, learner."""
    course = Course(
        id=course_id,
        title="Rust Fundamentals",
        category="Tech",
        mode="Online",
        level="Beginner",
        language="English",
        instructor="Aarav Menon",
        description="Systems programming with Rust.",
        tags=["rust", "systems"],
        price=4999,
        seats=30,
        duration_weeks=8,
        status="Live",
        demo_enabled=True,
        demo_max_per_learner=2,
        demo_capacity=12,
        demo_meet_url="https://meet.google.com/demo",
        demo_next_session=datetime(2026, 12, 15, 18, 0),
    )
    db.add(course)
    db.flush()

    batch = CourseBatch(
        course_id=course.id,
        name="Evening Cohort",
        capacity=30,
        mentor="Noor Khan",
        status="active",
        start_date=date(2026, 12, 15),
        end_date=date(2027, 1, 26),
        days=[1, 3, 5],
        start_time="19:30",
        duration_minutes=75,
        timezone="Asia/Kolkata",
        meet_url="https://meet.google.com/kflow-b1",
        holidays=[{"date": "2026-12-25", "label": "Christmas"}],
    )
    module = CourseSyllabus(
        course_id=course.id,
        order=0,
        title="Foundations & setup",
        summary="Core concepts.",
        topics=["Orientation", "First exercise"],
        sessions=2,
        status="published",
    )
    asset = CourseAsset(
        course_id=course.id,
        name="Course-syllabus.pdf",
        kind="PDF",
        size="412 KB",
        extra={"status": "indexed", "chunks": 12},
    )
    contact = Contact(
        name="Asha Rao",
        phone="+919999999999",
        email="asha@example.com",
        source="order",
    )
    joiner = DemoJoiner(
        course_id=course.id,
        name="Riya Sen",
        phone="+918888888888",
        email="riya@example.com",
        source="WhatsApp demo class",
        note="Asked about EMI options.",
        assigned_seat="Demo · Seat 3",
        status="pending",
        history=[{"date": "2026-12-14", "attended": True}],
    )
    db.add_all([batch, module, asset, contact, joiner])
    db.flush()

    enrollment = Enrollment(
        contact_id=contact.id,
        course_id=course.id,
        batch_id=batch.id,
        status="active",
        source="order",
        progress=40,
        current_module=2,
        last_active_at=datetime(2026, 12, 14, 10, 30),
    )
    db.add(enrollment)
    db.flush()
    db.add(Attendance(enrollment_id=enrollment.id, date=date(2026, 12, 14), mark="present"))
    db.commit()
    db.refresh(course)
    return course


def test_course_out_serializes_aggregate(db: Session) -> None:
    course = _seed_course(db)

    out = course_out(db, course)

    assert out.id == "CRS-01"
    assert out.cat == "Tech"
    assert out.status == "Live"
    # Aggregates come from enrollments, not from a stored counter.
    assert out.enrolled == 1
    assert out.prog == 40
    assert out.comp == 0
    assert out.stalled == 0
    assert out.modules == 1
    # No analytics pipeline yet.
    assert out.rating == 0.0
    assert out.drop.m == -1
    assert out.dist == []
    assert out.files[0].chunks == 12
    assert out.files[0].status == "indexed"


def test_course_out_serializes_batches_schedule_and_holidays(db: Session) -> None:
    course = _seed_course(db)

    batch = course_out(db, course).batches[0]

    assert batch.id
    assert batch.schedule.startDate == date(2026, 12, 15)
    assert batch.schedule.days == [1, 3, 5]
    assert batch.schedule.startTime == "19:30"
    assert batch.schedule.durationMinutes == 75
    assert batch.schedule.holidays[0].date == date(2026, 12, 25)
    assert batch.schedule.holidays[0].label == "Christmas"


def test_course_out_serializes_learners_and_attendance(db: Session) -> None:
    course = _seed_course(db)

    learner = course_out(db, course).learners[0]

    assert learner.name == "Asha Rao"
    assert learner.source == "order"
    assert learner.enrolledAt == date.today()
    assert learner.lastActiveAt == date(2026, 12, 14)
    assert learner.batchId is not None
    assert learner.attendance == {"2026-12-14": "present"}


def test_course_out_serializes_demo_policy_and_joiners(db: Session) -> None:
    course = _seed_course(db)

    out = course_out(db, course)

    assert out.demo.enabled is True
    assert out.demo.maxPerLearner == 2
    assert out.demo.capacity == 12
    assert out.demo.nextSession == datetime(2026, 12, 15, 18, 0)
    # Derived seat count: pending + approved joiners.
    assert out.demo.assigned == 1
    assert out.demoJoiners[0].note == "Asked about EMI options."
    assert out.demoJoiners[0].history[0].attended is True


def test_course_out_can_skip_learners(db: Session) -> None:
    course = _seed_course(db)

    out = course_out(db, course, include_learners=False)

    assert out.learners == []
    # Counts still reflect the enrollments.
    assert out.enrolled == 1


def test_course_detail_out_wraps_course(db: Session) -> None:
    course = _seed_course(db)

    response = course_detail_out(db, course)

    assert response.ok is True
    assert response.course.id == "CRS-01"


def test_course_detail_out_uses_camel_case_fields(db: Session) -> None:
    payload = course_detail_out(db, _seed_course(db)).model_dump(mode="json")

    course = payload["course"]
    assert course["durationWeeks"] == 8
    assert course["demo"]["maxPerLearner"] == 2
    assert course["batches"][0]["schedule"]["startDate"] == "2026-12-15"
    assert "demo_joiners" not in course


def test_next_course_id_continues_numeric_sequence(db: Session) -> None:
    assert next_course_id(db) == "CRS-01"
    _seed_course(db, course_id="CRS-01")
    _seed_course(db, course_id="CRS-07")
    db.commit()

    assert next_course_id(db) == "CRS-08"


def test_next_batch_id_is_scoped_to_course(db: Session) -> None:
    course = _seed_course(db, course_id="CRS-02")
    db.add(
        CourseBatch(
            id="CRS-02-B1",
            course_id=course.id,
            name="Weekend",
            capacity=20,
            status="enrolling",
        )
    )
    db.commit()

    assert next_batch_id(db, "CRS-02") == "CRS-02-B2"
    assert next_batch_id(db, "CRS-03") == "CRS-03-B1"
