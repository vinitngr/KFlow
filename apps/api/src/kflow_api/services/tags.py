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
    ENROLLED_TAG_NAME,
    ENROLLED_TAG_SLUG,
    UNPAID_ORDER_STATUSES,
    enrollment_batch_tag_name,
    enrollment_batch_tag_slug,
    enrollment_tag_name,
    enrollment_tag_slug,
    tag_slug,
    unpaid_tag_name,
    unpaid_tag_slug,
)
from kflow_db import ContactTag, Course, CourseBatch, Enrollment, Order, Tag

from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.tags import TagOut

TAG_TYPES = frozenset(
    {
        "manual",
        "enrollment",
        "payment",
        "refund",
        "wishlist",
        "waitlist",
        "campaign",
        "system",
        "kipps",
    }
)
# Tags owned by a business record. Their assignments follow that record's
# lifecycle instead of manual admin edits.
DERIVED_TAG_TYPES = frozenset(
    {"enrollment", "payment", "refund", "wishlist", "waitlist", "campaign", "system"}
)


def list_tags(db: Session) -> list[Tag]:
    return list(db.scalars(select(Tag).order_by(Tag.name, Tag.slug)))


def tag_or_404(db: Session, tag_id: str) -> Tag:
    tag = db.get(Tag, tag_id)
    if tag is None:
        raise ApiError(404, "NOT_FOUND", f"No tag with id {tag_id}")
    return tag


def tag_by_slug(db: Session, slug: str) -> Tag | None:
    return db.scalar(select(Tag).where(Tag.slug == slug))


def enrollment_tag_for_course(db: Session, course_id: str) -> Tag | None:
    return tag_by_slug(db, enrollment_tag_slug(course_id))


def enrollment_batch_tag_for_batch(db: Session, batch_id: str) -> Tag | None:
    return tag_by_slug(db, enrollment_batch_tag_slug(batch_id))


def unpaid_tag_for_course(db: Session, course_id: str) -> Tag | None:
    return tag_by_slug(db, unpaid_tag_slug(course_id))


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


def _sync_source_assignments(
    db: Session,
    *,
    contact_id: str,
    source_type: str,
    source_id: str,
    desired: list[Tag],
) -> None:
    """Replace one source record's tag rows with `desired`, keeping other sources."""
    desired_ids = {tag.id for tag in desired}
    existing = list(
        db.scalars(
            select(ContactTag).where(
                ContactTag.source_type == source_type,
                ContactTag.source_id == source_id,
            )
        )
    )
    for assignment in existing:
        if assignment.tag_id not in desired_ids:
            db.delete(assignment)
    if existing:
        db.flush()
    for tag in desired:
        assign_tag(
            db,
            contact_id=contact_id,
            tag_id=tag.id,
            source_type=source_type,
            source_id=source_id,
        )


def on_enrollment_changed(db: Session, enrollment: Enrollment) -> None:
    """Reconcile one enrollment's derived tags.

    Every active enrollment contributes three tags: the fundamental `enrolled`
    tag, the course tag, and (when pinned to a batch) the batch tag. All
    assignments are keyed to this enrollment (`source_type="enrollment"`,
    `source_id=enrollment.id`), so dropping it or changing its batch removes
    only its own rows. A tag disappears from the contact automatically once
    no other active enrollment still contributes it.
    """
    desired: list[Tag] = []
    if enrollment.status in ACTIVE_ENROLLMENT_STATUSES:
        course = db.get(Course, enrollment.course_id)
        if course is not None:
            desired.append(
                ensure_tag(
                    db,
                    slug=ENROLLED_TAG_SLUG,
                    name=ENROLLED_TAG_NAME,
                    type="enrollment",
                )
            )
            desired.append(
                ensure_tag(
                    db,
                    slug=enrollment_tag_slug(course.id),
                    name=enrollment_tag_name(course.title),
                    type="enrollment",
                )
            )
            if enrollment.batch_id:
                batch = db.get(CourseBatch, enrollment.batch_id)
                if batch is not None:
                    desired.append(
                        ensure_tag(
                            db,
                            slug=enrollment_batch_tag_slug(batch.id),
                            name=enrollment_batch_tag_name(course.title, batch.name),
                            type="enrollment",
                        )
                    )

    _sync_source_assignments(
        db,
        contact_id=enrollment.contact_id,
        source_type="enrollment",
        source_id=enrollment.id,
        desired=desired,
    )


def on_order_changed(db: Session, order: Order) -> None:
    """Reconcile one order's derived unpaid-course tag.

    Unpaid is independent of enrollment state: a seat-hold learner can carry
    both `enrolled*` and `unpaid-{course_id}` tags. Assignments are keyed to
    the order row (`source_type="order"`, `source_id=order.id`) so paying or
    cancelling one order removes only its contribution; an older unpaid order
    keeps the tag until no active unpaid order for that course remains.
    """
    desired: list[Tag] = []
    if order.status in UNPAID_ORDER_STATUSES:
        course = db.get(Course, order.course_id)
        if course is not None:
            desired.append(
                ensure_tag(
                    db,
                    slug=unpaid_tag_slug(course.id),
                    name=unpaid_tag_name(course.title),
                    type="payment",
                )
            )
    _sync_source_assignments(
        db,
        contact_id=order.contact_id,
        source_type="order",
        source_id=order.id,
        desired=desired,
    )


def sync_course_tag_name(db: Session, course: Course) -> None:
    tag = enrollment_tag_for_course(db, course.id)
    if tag is not None:
        tag.name = enrollment_tag_name(course.title)
    unpaid = unpaid_tag_for_course(db, course.id)
    if unpaid is not None:
        unpaid.name = unpaid_tag_name(course.title)


def sync_batch_tag_name(db: Session, batch: CourseBatch) -> None:
    tag = enrollment_batch_tag_for_batch(db, batch.id)
    course = db.get(Course, batch.course_id)
    if tag is not None and course is not None:
        tag.name = enrollment_batch_tag_name(course.title, batch.name)


def reconcile_enrollment_tags(db: Session) -> tuple[int, set[str]]:
    """Reconcile derived enrollment tags and return affected contact ids.

    Callers that mirror to Kipps (boot bootstrap) need to know which contacts
    changed so the remote contact tags are pushed even when the local write is
    just an idempotent cleanup.
    """
    changed = 0
    affected: set[str] = set()
    enrollments = list(
        db.scalars(select(Enrollment).order_by(Enrollment.enrolled_at, Enrollment.id))
    )
    for enrollment in enrollments:
        before = {
            row.tag_id
            for row in db.scalars(
                select(ContactTag).where(
                    ContactTag.source_type == "enrollment",
                    ContactTag.source_id == enrollment.id,
                )
            )
        }
        on_enrollment_changed(db, enrollment)
        after = {
            row.tag_id
            for row in db.scalars(
                select(ContactTag).where(
                    ContactTag.source_type == "enrollment",
                    ContactTag.source_id == enrollment.id,
                )
            )
        }
        if before != after:
            changed += 1
            affected.add(enrollment.contact_id)
    changed += remove_stale_kipps_assignments(db, affected=affected)
    return changed, affected


def backfill_enrollment_tags(db: Session) -> int:
    """Reconcile enrollment tags for existing rows (idempotent, boot-time)."""
    changed, _affected = reconcile_enrollment_tags(db)
    db.commit()
    return changed


def reconcile_order_tags(
    db: Session, *, affected: set[str] | None = None
) -> int:
    """Reconcile unpaid-course tags for existing orders and report changed contacts."""
    changed = 0
    orders = list(db.scalars(select(Order).order_by(Order.created_at, Order.id)))
    for order in orders:
        before = {
            row.tag_id
            for row in db.scalars(
                select(ContactTag).where(
                    ContactTag.source_type == "order",
                    ContactTag.source_id == order.id,
                )
            )
        }
        on_order_changed(db, order)
        after = {
            row.tag_id
            for row in db.scalars(
                select(ContactTag).where(
                    ContactTag.source_type == "order",
                    ContactTag.source_id == order.id,
                )
            )
        }
        if before != after:
            changed += 1
            if affected is not None:
                affected.add(order.contact_id)
    return changed


def backfill_order_tags(db: Session) -> int:
    """Reconcile unpaid-course tags for existing orders (idempotent, boot-time)."""
    changed = reconcile_order_tags(db)
    db.commit()
    return changed


def remove_stale_kipps_assignments(
    db: Session, *, affected: set[str] | None = None
) -> int:
    """Drop `kipps`-sourced rows for tags KFlow owns.

    Pull used to import every remote tag as `source_type="kipps"`, which made
    a derived tag (e.g. Enrolled: Course) linger after its source record was
    removed. Only locally imported `kipps` tags should carry imported rows.
    """
    rows = list(
        db.scalars(
            select(ContactTag)
            .join(Tag, Tag.id == ContactTag.tag_id)
            .where(
                ContactTag.source_type == "kipps",
                Tag.type != "kipps",
            )
        )
    )
    if affected is not None:
        affected.update(row.contact_id for row in rows)
    for row in rows:
        db.delete(row)
    if rows:
        db.flush()
    return len(rows)
