"""Contact queries, phone identity, and serialization.

Contacts are deduplicated by normalized phone across every channel (chat,
orders, demos, manual). Enrollment history is read from `enrollments`; nothing
course-related is stored on the contact row itself.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from kflow_core import merge_interest_level, normalize_phone
from kflow_db import (
    Contact,
    ContactTag,
    Course,
    CourseBatch,
    DemandEntry,
    Enrollment,
    Order,
)

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.contacts import (
    ContactCreateRequest,
    ContactEnrollmentOut,
    ContactOut,
)
from kflow_api.services import tags as tag_service

_PLACEHOLDER_NAME = re.compile(r"^lead \d{4}$", re.IGNORECASE)


@dataclass(frozen=True)
class RepairSummary:
    merged: int = 0
    renamed: int = 0
    normalized: int = 0


def contact_or_404(db: Session, contact_id: str) -> Contact:
    contact = db.get(Contact, contact_id)
    if contact is None:
        raise ApiError(404, "NOT_FOUND", f"No contact with id {contact_id}")
    return contact


def phone_candidates(phone: str) -> list[str]:
    """Every stored spelling that may represent the same phone number.

    Existing rows predate normalization, so lookup has to match the raw value,
    the canonical value, and the bare digits. New writes always use the
    canonical form.
    """
    raw = (phone or "").strip()
    if not raw:
        return []
    canonical = normalize_phone(raw)
    digits = re.sub(r"\D", "", canonical)
    values = [raw, canonical]
    if digits:
        values.extend([digits, f"+{digits}"])
    return list(dict.fromkeys(value for value in values if value))


def find_contact_by_phone(db: Session, phone: str) -> Contact | None:
    candidates = phone_candidates(phone)
    if not candidates:
        return None
    return db.scalar(
        select(Contact)
        .where(Contact.phone.in_(candidates))
        .order_by(Contact.created_at, Contact.id)
        .limit(1)
    )


def is_placeholder_name(name: str, phone: str) -> bool:
    """True when a name carries no identity beyond the phone number."""
    value = (name or "").strip()
    if not value:
        return True
    if _PLACEHOLDER_NAME.match(value):
        return True
    digits = re.sub(r"\D", "", value)
    if not digits or re.search(r"[A-Za-z]", value):
        return False
    return digits == re.sub(r"\D", "", phone or "")


def display_name_for_phone(phone: str) -> str:
    """Readable fallback for a contact created from a phone alone."""
    digits = re.sub(r"\D", "", normalize_phone(phone))
    return f"Lead {digits[-4:]}" if digits else "Lead"


def contact_for_phone(
    db: Session,
    *,
    name: str,
    phone: str,
    email: str | None = None,
    source: str = "chat",
    overwrite_name: bool = False,
) -> Contact:
    """One contact row per phone across chat, orders, demos, and manual entry.

    An existing real name is authoritative: enrollment/chat writes fill a
    placeholder or empty name, but never rename a known contact just because
    the same phone was submitted with a different name. Renames are explicit
    admin actions (`overwrite_name=True` at trusted call sites).
    """
    canonical = normalize_phone(phone)
    incoming_name = (name or "").strip()
    contact = find_contact_by_phone(db, canonical)
    if contact is None:
        contact = Contact(
            name=incoming_name or display_name_for_phone(canonical),
            phone=canonical,
            email=email,
            source=source,
        )
        db.add(contact)
        db.flush()
        return contact

    if contact.phone != canonical:
        contact.phone = canonical
    if incoming_name and not is_placeholder_name(incoming_name, canonical):
        if overwrite_name or is_placeholder_name(contact.name, contact.phone):
            contact.name = incoming_name
    if email and not contact.email:
        contact.email = email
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
    canonical = normalize_phone(payload.phone)
    if find_contact_by_phone(db, canonical) is not None:
        raise ApiError(409, "CONFLICT", "A contact with that phone already exists")
    contact = Contact(
        name=payload.name.strip(),
        phone=canonical,
        email=str(payload.email) if payload.email else None,
        source=payload.source,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def _relation_count(db: Session, contact: Contact) -> int:
    models = (Enrollment, Order, ContactTag, DemandEntry)
    return sum(
        int(
            db.scalar(
                select(func.count())
                .select_from(model)
                .where(model.contact_id == contact.id)
            )
            or 0
        )
        for model in models
    )


def _primary_contact(db: Session, group: list[Contact]) -> Contact:
    """Prefer the row that already owns the Kipps mirror, then the richest row."""
    return max(
        group,
        key=lambda contact: (
            bool(contact.kipps_contact_id),
            _relation_count(db, contact),
            -contact.created_at.timestamp(),
        ),
    )


def _merge_contact(db: Session, primary: Contact, duplicate: Contact) -> None:
    canonical = normalize_phone(primary.phone)
    if primary.phone != canonical:
        primary.phone = canonical
    if is_placeholder_name(primary.name, primary.phone) and not is_placeholder_name(
        duplicate.name, duplicate.phone
    ):
        primary.name = duplicate.name.strip()
    if not primary.email and duplicate.email:
        primary.email = duplicate.email
    if not primary.kipps_contact_id and duplicate.kipps_contact_id:
        primary.kipps_contact_id = duplicate.kipps_contact_id
        primary.kipps_synced_at = duplicate.kipps_synced_at

    db.execute(
        update(Order).where(Order.contact_id == duplicate.id).values(contact_id=primary.id)
    )
    db.execute(
        update(Enrollment)
        .where(Enrollment.contact_id == duplicate.id)
        .values(contact_id=primary.id)
    )
    for assignment in list(
        db.scalars(select(ContactTag).where(ContactTag.contact_id == duplicate.id))
    ):
        clash = db.scalar(
            select(ContactTag).where(
                ContactTag.contact_id == primary.id,
                ContactTag.tag_id == assignment.tag_id,
                ContactTag.source_type == assignment.source_type,
                ContactTag.source_id == assignment.source_id,
            )
        )
        if clash is not None:
            db.delete(assignment)
        else:
            assignment.contact_id = primary.id
    for entry in list(
        db.scalars(select(DemandEntry).where(DemandEntry.contact_id == duplicate.id))
    ):
        clash = db.scalar(
            select(DemandEntry).where(
                DemandEntry.topic_id == entry.topic_id,
                DemandEntry.phone == canonical,
                DemandEntry.id != entry.id,
            )
        )
        if clash is not None:
            if clash.contact_id is None:
                clash.contact_id = primary.id
            clash.ask_count = (clash.ask_count or 1) + (entry.ask_count or 1)
            clash.interest_level = merge_interest_level(
                clash.interest_level, entry.interest_level
            )
            # The duplicate entry is dropped; its wishlist tag row would
            # otherwise linger with no source record behind it.
            db.execute(
                delete(ContactTag).where(
                    ContactTag.source_type == "wishlist",
                    ContactTag.source_id == entry.id,
                )
            )
            db.delete(entry)
        else:
            entry.contact_id = primary.id
            entry.phone = canonical
    db.flush()
    db.delete(duplicate)
    db.flush()


def repair_contacts(db: Session) -> RepairSummary:
    """Merge duplicate contacts by normalized phone and canonicalize phones.

    Older rows were created from whatever spelling the channel sent, so the
    same person could appear twice. The richest row (Kipps id first) survives;
    orders, enrollments, tags, and demand entries move to it. Phone-only names
    become readable placeholders instead of showing the number twice.
    """
    groups: dict[str, list[Contact]] = {}
    for contact in db.scalars(select(Contact).order_by(Contact.created_at, Contact.id)):
        canonical = normalize_phone(contact.phone)
        if not re.sub(r"\D", "", canonical):
            continue
        groups.setdefault(canonical, []).append(contact)

    merged = renamed = normalized = 0
    for canonical, group in groups.items():
        primary = _primary_contact(db, group)
        for contact in group:
            if contact is primary:
                continue
            _merge_contact(db, primary, contact)
            merged += 1
        if primary.phone != canonical:
            primary.phone = canonical
            normalized += 1
        if is_placeholder_name(primary.name, primary.phone):
            primary.name = display_name_for_phone(primary.phone)
            renamed += 1
    db.commit()
    return RepairSummary(merged=merged, renamed=renamed, normalized=normalized)
