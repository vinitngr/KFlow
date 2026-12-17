"""Wishlist tags derived from demand topics and waitlist entries."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_core import demand_tag_name, demand_tag_slug
from kflow_db import ContactTag, DemandEntry, DemandTopic, Tag

from kflow_api.services import contacts as contact_service
from kflow_api.services import tags as tag_service


def ensure_demand_tag(db: Session, topic: DemandTopic) -> Tag:
    return tag_service.ensure_tag(
        db,
        slug=demand_tag_slug(topic.id),
        name=demand_tag_name(topic.topic),
        type="wishlist",
    )


def assign_entry_tag(db: Session, topic: DemandTopic, entry: DemandEntry) -> None:
    if entry.contact_id is None:
        return
    tag = ensure_demand_tag(db, topic)
    tag_service.assign_tag(
        db,
        contact_id=entry.contact_id,
        tag_id=tag.id,
        source_type="wishlist",
        source_id=entry.id,
    )


def rename_demand_tag(db: Session, topic_id: str, topic_name: str) -> None:
    tag = db.scalar(select(Tag).where(Tag.slug == demand_tag_slug(topic_id)))
    if tag is not None:
        tag.name = demand_tag_name(topic_name)


def backfill_demand_tags(
    db: Session, *, affected: set[str] | None = None
) -> int:
    """Attach the wishlist tag to existing demand entries (idempotent)."""
    assigned = 0
    topics = list(db.scalars(select(DemandTopic).order_by(DemandTopic.created_at, DemandTopic.id)))
    for topic in topics:
        tag = ensure_demand_tag(db, topic)
        entries = list(
            db.scalars(
                select(DemandEntry)
                .where(DemandEntry.topic_id == topic.id)
                .order_by(DemandEntry.created_at, DemandEntry.id)
            )
        )
        for entry in entries:
            if entry.contact_id is None and entry.phone:
                contact = contact_service.find_contact_by_phone(db, entry.phone)
                if contact is not None:
                    entry.contact_id = contact.id
            if entry.contact_id is None:
                continue
            existing = db.scalar(
                select(ContactTag).where(
                    ContactTag.contact_id == entry.contact_id,
                    ContactTag.tag_id == tag.id,
                    ContactTag.source_type == "wishlist",
                    ContactTag.source_id == entry.id,
                )
            )
            if existing is None:
                tag_service.assign_tag(
                    db,
                    contact_id=entry.contact_id,
                    tag_id=tag.id,
                    source_type="wishlist",
                    source_id=entry.id,
                )
                if affected is not None:
                    affected.add(entry.contact_id)
                assigned += 1
    db.commit()
    return assigned
