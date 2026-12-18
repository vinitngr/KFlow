from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, utcnow
from .organization import DEFAULT_ORG_ID

# ---------------------------------------------------------------------------
# Course domain
#
# A single `contacts` table is the source of truth for every person who has
# ever interacted with the workspace (chat, direct, order, demo, waitlist).
# Course/batch membership is expressed through `enrollments` (one row per
# contact per course), so a contact can belong to several courses at once.
# Attendance is its own table keyed by enrollment + day, written when a mentor
# marks a session from the admin panel. Demo-class registrants live in a
# separate table: they are prospects with a demo cap and an approval lifecycle,
# not enrolled students yet.
# ---------------------------------------------------------------------------


class Contact(Base):
    """One person who has reached out or been added, regardless of channel.

    `source` records how they first arrived (chat, order, demo, manual,
    waitlist). Enrollment history is deliberately NOT stored here — it lives
    in `enrollments` so one contact can hold many course references.
    """

    __tablename__ = "contacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="chat")
    # Kipps contact mirror metadata. `kipps_contact_id` is the remote UUID.
    kipps_contact_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True, unique=True, index=True
    )
    kipps_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    enrollments: Mapped[list[Enrollment]] = relationship(
        back_populates="contact", cascade="all, delete-orphan"
    )
    tag_assignments: Mapped[list["ContactTag"]] = relationship(
        back_populates="contact", cascade="all, delete-orphan"
    )


class Course(Base):
    """Course metadata. Batches, syllabus, assets and demo joiners hang off it."""

    __tablename__ = "courses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    mode: Mapped[str] = mapped_column(String(40), nullable=False)
    level: Mapped[str | None] = mapped_column(String(40), nullable=True)
    language: Mapped[str | None] = mapped_column(String(80), nullable=True)
    instructor: Mapped[str | None] = mapped_column(String(120), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    banner_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    banner_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    banner_mime: Mapped[str | None] = mapped_column(String(80), nullable=True)
    tags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    price: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    seats: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_weeks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Draft")
    # Optional link to the demand signal that created this course. Kept as a
    # plain string until the demand module gets its own table.
    demand_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    # Demo-class policy. Demo joiners are prospects, not enrollments, so the
    # cap, capacity and Meet link live on the course the agent quotes from.
    demo_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    demo_max_per_learner: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    demo_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    demo_meet_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    demo_next_session: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # When a Meet join log was last imported. Written by the manual sync stub
    # until the real Meet contract is confirmed.
    last_meet_sync_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    batches: Mapped[list[CourseBatch]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )
    syllabus: Mapped[list[CourseSyllabus]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )
    assets: Mapped[list[CourseAsset]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )
    demo_joiners: Mapped[list[DemoJoiner]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )
    enrollments: Mapped[list[Enrollment]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )


class CourseBatch(Base):
    """A cohort/time-slot of a course. Each batch owns its own calendar,
    timing, Meet link and leave dates."""

    __tablename__ = "course_batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    course_id: Mapped[str] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mentor: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="enrolling")
    start_date: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    # Weekdays the batch runs (0=Sunday … 6=Saturday).
    days: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    start_time: Mapped[str | None] = mapped_column(String(10), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    timezone: Mapped[str | None] = mapped_column(String(60), nullable=True)
    meet_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Explicit leave dates on top of the weekly off days.
    holidays: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    # Freeze point for schedule progress while the batch is paused; cleared on
    # resume so the calendar keeps counting from where it stopped.
    paused_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    course: Mapped[Course] = relationship(back_populates="batches")
    enrollments: Mapped[list[Enrollment]] = relationship(back_populates="batch")
    demo_joiners: Mapped[list[DemoJoiner]] = relationship(back_populates="preferred_batch")


class Enrollment(Base):
    """Contact ↔ course membership, optionally pinned to one batch.

    One row per (contact, course); a contact enrolled in several courses gets
    several rows. `progress`/`current_module`/`last_active_at` feed the refund
    and stalled-learner policies.
    """

    __tablename__ = "enrollments"
    # Multiple active rows are allowed when `enrollmentPolicy.
    # oneActiveEnrollmentPerCourse` is off; the rule is enforced in the
    # service/core layer rather than by a table constraint.

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: f"ENR-{uuid4().hex[:16]}")
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    contact_id: Mapped[str] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    course_id: Mapped[str] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True, nullable=False
    )
    batch_id: Mapped[str | None] = mapped_column(
        ForeignKey("course_batches.id", ondelete="SET NULL"), index=True, nullable=True
    )
    enrolled_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_module: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    contact: Mapped[Contact] = relationship(back_populates="enrollments")
    course: Mapped[Course] = relationship(back_populates="enrollments")
    batch: Mapped[CourseBatch | None] = relationship(back_populates="enrollments")
    attendance: Mapped[list[Attendance]] = relationship(
        back_populates="enrollment", cascade="all, delete-orphan"
    )


class Attendance(Base):
    """A single day's mark for one enrollment, assigned by the mentor."""

    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("enrollment_id", "date", name="uq_attendance_enrollment_date"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    enrollment_id: Mapped[str] = mapped_column(
        ForeignKey("enrollments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    date: Mapped[datetime] = mapped_column(Date, nullable=False)
    mark: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    enrollment: Mapped[Enrollment] = relationship(back_populates="attendance")


class CourseSyllabus(Base):
    """One ordered syllabus module for a course."""

    __tablename__ = "course_syllabus"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    course_id: Mapped[str] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True, nullable=False
    )
    order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    topics: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    sessions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    course: Mapped[Course] = relationship(back_populates="syllabus")


class CourseAsset(Base):
    """A course file the agent may serve (syllabus PDF, notes, FAQ).

    No chunking/embedding yet: `extra` is a JSON reference so a knowledge
    base can attach later without changing this table.
    """

    __tablename__ = "course_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    course_id: Mapped[str] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    # What the file is for ("Week 2 practice worksheet", "Refund policy doc").
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    size: Mapped[str | None] = mapped_column(String(40), nullable=True)
    url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    extra: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    course: Mapped[Course] = relationship(back_populates="assets")


class DemoJoiner(Base):
    """A prospect who registered for a demo class.

    Separate from `enrollments`: demo joiners are not students yet. They carry
    a demo cap (`maxPerLearner` on the course), an approval lifecycle and a
    distinct Meet link. `history` is a JSON list of {date, attended}.
    """

    __tablename__ = "demo_joiners"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    course_id: Mapped[str] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    source: Mapped[str | None] = mapped_column(String(80), nullable=True)
    # Free-text note from the WhatsApp flow or the admin (e.g. "asked about EMI").
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    preferred_batch_id: Mapped[str | None] = mapped_column(
        ForeignKey("course_batches.id", ondelete="SET NULL"), index=True, nullable=True
    )
    assigned_seat: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    history: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    course: Mapped[Course] = relationship(back_populates="demo_joiners")
    preferred_batch: Mapped[CourseBatch | None] = relationship(back_populates="demo_joiners")
