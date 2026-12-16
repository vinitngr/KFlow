"""Contact queries and serialization.

Contacts are deduplicated by phone across every channel (chat, orders, demos,
manual). Enrollment history is read from `enrollments`; nothing course-related
is stored on the contact row itself.
"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from kflow_db import Contact, Course, CourseBatch, Enrollment

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.contacts import (
    ContactCreateRequest,
    ContactEnrollmentOut,
    ContactOut,
)
from kflow_api.services import tags as tag_service


def contact_or_404(db: Session, contact_id: str) -> Contact:
    contact = db.get(Contact, contact_id)
    if contact is None:
        raise ApiError(404, "NOT_FOUND", f"No contact with id {contact_id}")
    return contact


def contact_out(db: Session, contact: Contact) -> ContactOut:
    enrollments = list(
        db.scalars(
            select(Enrollment)
            .where(Enrollment.contact_id == contact.id)
            .order_by(Enrollment.enrolled_at.desc(), Enrollment.id)
        )
    )
    refs: list[ContactEnrollmentOut] = []
    for enrollment in enrollments:
        course = db.get(Course, enrollment.course_id)
        batch = db.get(CourseBatch, enrollment.batch_id) if enrollment.batch_id else None
        refs.append(
            ContactEnrollmentOut(
                id=enrollment.id,
                courseId=enrollment.course_id,
                courseTitle=course.title if course else "",
                batchId=enrollment.batch_id,
                batchName=batch.name if batch else None,
                status=enrollment.status,
                progress=enrollment.progress,
                enrolledAt=enrollment.enrolled_at,
            )
        )
    return ContactOut(
        id=contact.id,
        name=contact.name,
        phone=contact.phone,
        email=contact.email,
        source=contact.source,
        createdAt=contact.created_at,
        enrollments=refs,
        tags=[tag_service.tag_out(tag) for tag in tag_service.contact_tags_for(db, contact.id)],
        kippsContactId=contact.kipps_contact_id,
        kippsSyncedAt=contact.kipps_synced_at,
    )


def list_contacts(
    db: Session,
    *,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Contact], int]:
    stmt = select(Contact)
    term = (search or "").strip()
    if term:
        pattern = f"%{term}%"
        stmt = stmt.where(
            or_(
                Contact.name.ilike(pattern),
                Contact.phone.ilike(pattern),
                Contact.email.ilike(pattern),
            )
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(
        db.scalars(stmt.order_by(Contact.created_at.desc(), Contact.id).limit(limit).offset(offset))
    )
    return rows, total


def create_contact(db: Session, payload: ContactCreateRequest) -> Contact:
    phone = payload.phone.strip()
    if db.scalar(select(Contact).where(Contact.phone == phone)) is not None:
        raise ApiError(409, "CONFLICT", "A contact with that phone already exists")
    contact = Contact(
        name=payload.name.strip(),
        phone=phone,
        email=str(payload.email) if payload.email else None,
        source=payload.source,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact
