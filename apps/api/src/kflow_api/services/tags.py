"""Local tag definitions, contact assignments, and enrollment auto-tags.

The database is the source of truth. Mutations that can be part of a larger
transaction (`ensure_tag`, `assign_tag`, `remove_assignment`,
`on_enrollment_changed`) flush but leave committing to the caller. Kipps
mirroring happens separately after the local commit (see `tag_sync`).
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from kflow_core import (
    ACTIVE_ENROLLMENT_STATUSES,
    enrollment_tag_name,
    enrollment_tag_slug,
    tag_slug,
)
from kflow_db import ContactTag, Course, Enrollment, Tag

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.tags import TagOut

TAG_TYPES = frozenset(
    {"manual", "enrollment", "refund", "wishlist", "waitlist", "campaign", "system", "kipps"}
)
# Tags owned by a business record. Their assignments follow that record's
# lifecycle instead of manual admin edits.
DERIVED_TAG_TYPES = frozenset(
    {"enrollment", "refund", "wishlist", "waitlist", "campaign", "system"}
)


def list_tags(db: Session) -> list[Tag]:
    return list(db.scalars(select(Tag).order_by(Tag.name, Tag.slug)))


def tag_or_404(db: Session, tag_id: str) -> Tag:
    tag = db.get(Tag, tag_id)
    if tag is None:
        raise ApiError(404, "NOT_FOUND", f"No tag with id {tag_id}")
    return tag


def enrollment_tag_for_course(db: Session, course_id: str) -> Tag | None:
    return db.scalar(
        select(Tag).where(Tag.slug == enrollment_tag_slug(course_id))
    )


def tag_out(tag: Tag) -> TagOut:
    return TagOut(
        id=tag.id,
        name=tag.name,
        slug=tag.slug,
        type=tag.type,
        kippsTagId=tag.kipps_tag_id,
        createdAt=tag.created_at,
    )


def is_derived_tag(tag: Tag) -> bool:
    return tag.type in DERIVED_TAG_TYPES


def ensure_tag(db: Session, *, slug: str, name: str, type: str) -> Tag:
    """Get-or-create by slug. An existing tag's display name tracks its source."""
    if type not in TAG_TYPES:
        raise ApiError(400, "VALIDATION_ERROR", f"Unknown tag type: {type}")
    normalized = tag_slug(slug)
    if not normalized:
        raise ApiError(400, "VALIDATION_ERROR", "A tag slug is required")
    existing = db.scalar(select(Tag).where(Tag.slug == normalized))
    if existing is not None:
        if existing.name != name:
            existing.name = name
        return existing
    tag = Tag(slug=normalized, name=name, type=type)
    db.add(tag)
    db.flush()
    return tag


def create_tag(db: Session, *, slug: str, name: str, type: str = "manual") -> Tag:
    normalized = tag_slug(slug)
    if not normalized:
        raise ApiError(400, "VALIDATION_ERROR", "A tag slug is required")
    if type not in TAG_TYPES:
        raise ApiError(400, "VALIDATION_ERROR", f"Unknown tag type: {type}")
    if db.scalar(select(Tag).where(Tag.slug == normalized)) is not None:
        raise ApiError(409, "CONFLICT", f"A tag with slug {normalized} already exists")
    tag = Tag(slug=normalized, name=name.strip() or normalized, type=type)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


def delete_tag(db: Session, tag: Tag) -> None:
    """Delete a tag and its assignments locally; source records stay intact."""
    db.execute(delete(ContactTag).where(ContactTag.tag_id == tag.id))
    db.delete(tag)
    db.commit()


def assign_tag(
    db: Session,
    *,
    contact_id: str,
    tag_id: str,
    source_type: str,
    source_id: str = "",
) -> ContactTag:
    existing = db.scalar(
        select(ContactTag).where(
            ContactTag.contact_id == contact_id,
            ContactTag.tag_id == tag_id,
            ContactTag.source_type == source_type,
            ContactTag.source_id == source_id,
        )
    )
    if existing is not None:
        return existing
    assignment = ContactTag(
        contact_id=contact_id,
        tag_id=tag_id,
        source_type=source_type,
        source_id=source_id,
    )
    db.add(assignment)
    db.flush()
    return assignment


def remove_assignment(db: Session, *, source_type: str, source_id: str) -> int:
    rows = list(
        db.scalars(
            select(ContactTag).where(
                ContactTag.source_type == source_type,
                ContactTag.source_id == source_id,
            )
        )
    )
    for row in rows:
        db.delete(row)
    if rows:
        db.flush()
    return len(rows)


def remove_contact_tag(
    db: Session,
    *,
    contact_id: str,
    tag_id: str,
    source_type: str = "manual",
    source_id: str = "",
) -> bool:
    rows = list(
        db.scalars(
            select(ContactTag).where(
                ContactTag.contact_id == contact_id,
                ContactTag.tag_id == tag_id,
                ContactTag.source_type == source_type,
                ContactTag.source_id == source_id,
            )
        )
    )
    for row in rows:
        db.delete(row)
    if rows:
        db.flush()
    return bool(rows)


def contact_tags_for(db: Session, contact_id: str) -> list[Tag]:
    return list(
        db.scalars(
            select(Tag)
            .join(ContactTag, ContactTag.tag_id == Tag.id)
            .where(ContactTag.contact_id == contact_id)
            .distinct()
            .order_by(Tag.name, Tag.slug)
        )
    )


def contact_tag_sources(db: Session, *, contact_id: str, tag_id: str) -> list[str]:
    return list(
        db.scalars(
            select(ContactTag.source_type)
            .where(ContactTag.contact_id == contact_id, ContactTag.tag_id == tag_id)
            .distinct()
            .order_by(ContactTag.source_type)
        )
    )


def tags_for_contact_sync(db: Session, contact_id: str) -> list[Tag]:
    """All assigned tags with sync metadata (`kipps_tag_id`)."""
    return contact_tags_for(db, contact_id)


def on_enrollment_changed(db: Session, enrollment: Enrollment) -> None:
    """Assign the course tag while enrolled; remove that assignment on drop."""
    if enrollment.status in ACTIVE_ENROLLMENT_STATUSES:
        course = db.get(Course, enrollment.course_id)
        if course is None:
            return
        tag = ensure_tag(
            db,
            slug=enrollment_tag_slug(course.id),
            name=enrollment_tag_name(course.title),
            type="enrollment",
        )
        assign_tag(
            db,
            contact_id=enrollment.contact_id,
            tag_id=tag.id,
            source_type="enrollment",
            source_id=enrollment.id,
        )
        return
    remove_assignment(db, source_type="enrollment", source_id=enrollment.id)
