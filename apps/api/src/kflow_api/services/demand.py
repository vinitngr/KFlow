"""Demand radar: capture from Kipps and manage from the dashboard.

Two tables: `demand_topics` (one row per wanted topic) and `demand_entries`
(one row per ask, optionally linked to a `contacts` row by phone). Matching
and merge rules live in `kflow_core`. Kipps capture lives in `demand_capture`;
derived wishlist tags live in `demand_tags`.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from kflow_core import (
    DEMAND_STATUSES,
    demand_tag_slug,
    normalize_topic,
    topic_tokens,
)
from kflow_db import (
    Contact,
    Course,
    DemandEntry,
    DemandTopic,
    Tag,
    utcnow,
)

from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.demand import (
    DemandDayOut,
    DemandEntryOut,
    DemandListResponse,
    DemandSignalOut,
    DemandSummaryOut,
    DemandUpdateRequest,
)
from kflow_api.services import demand_tags
from kflow_api.services import tags as tag_service
from kflow_api.services.demand_capture import record_demand  # re-export for callers
from kflow_api.services.demand_tags import backfill_demand_tags  # re-export for callers


def list_demand(db: Session) -> list[DemandTopic]:
    return list(
        db.scalars(
            select(DemandTopic).order_by(DemandTopic.created_at.desc(), DemandTopic.id)
        )
    )


def demand_or_404(db: Session, demand_id: str) -> DemandTopic:
    topic = db.get(DemandTopic, demand_id)
    if topic is None:
        raise ApiError(404, "NOT_FOUND", f"No demand signal with id {demand_id}")
    return topic


def _entries_for_topic(db: Session, topic_id: str) -> list[DemandEntry]:
    return list(
        db.scalars(
            select(DemandEntry)
            .where(DemandEntry.topic_id == topic_id)
            .order_by(DemandEntry.created_at.desc(), DemandEntry.id)
        )
    )


def _unit_price(db: Session, topic: DemandTopic) -> int:
    if topic.linked_course_id:
        course = db.get(Course, topic.linked_course_id)
        if course is not None and course.price:
            return course.price
    if topic.budget_min is not None and topic.budget_max is not None:
        return (topic.budget_min + topic.budget_max) // 2
    return topic.budget_max or topic.budget_min or 0


def _ask_weight(entry: DemandEntry) -> int:
    return max(int(entry.ask_count or 1), 1)


def _day_window(entries: list[DemandEntry], days: int) -> tuple[list[int], int | None]:
    """Count asks per UTC day for the last `days` days (oldest first)."""
    today = utcnow().date()
    start = today - timedelta(days=days - 1)
    buckets = {start + timedelta(days=offset): 0 for offset in range(days)}
    for entry in entries:
        day = entry.created_at.date()
        if day in buckets:
            buckets[day] += _ask_weight(entry)
    return [buckets[start + timedelta(days=offset)] for offset in range(days)], None


def _trend_pct(entries: list[DemandEntry]) -> int:
    today = utcnow().date()
    recent_start = today - timedelta(days=6)
    previous_start = today - timedelta(days=13)
    recent = 0
    previous = 0
    for entry in entries:
        day = entry.created_at.date()
        weight = _ask_weight(entry)
        if day >= recent_start:
            recent += weight
        elif day >= previous_start:
            previous += weight
    if previous == 0:
        return 100 if recent > 0 else 0
    return round((recent - previous) / previous * 100)


def _entry_out(db: Session, entry: DemandEntry) -> DemandEntryOut:
    contact = db.get(Contact, entry.contact_id) if entry.contact_id else None
    return DemandEntryOut(
        id=entry.id,
        contactId=entry.contact_id,
        learnerName=contact.name if contact else None,
        phone=entry.phone or (contact.phone if contact else None),
        email=contact.email if contact else None,
        format=entry.format,
        level=entry.level,
        budgetMin=entry.budget_min,
        budgetMax=entry.budget_max,
        notes=entry.notes,
        askedTopic=entry.asked_topic,
        source=entry.source,
        conversationId=entry.conversation_id,
        askCount=_ask_weight(entry),
        interestLevel=entry.interest_level or "casual",
        tags=[tag.name for tag in tag_service.contact_tags_for(db, contact.id) if tag.type != "wishlist"] if contact else [],
        createdAt=entry.created_at.isoformat(),
        updatedAt=entry.updated_at.isoformat(),
    )


def _signal_out(db: Session, topic: DemandTopic) -> DemandSignalOut:
    entries = _entries_for_topic(db, topic.id)
    rows = [_entry_out(db, entry) for entry in entries]
    waitlist_count = sum(1 for row in rows if row.contactId is not None)
    total_asks = sum(_ask_weight(entry) for entry in entries)
    spark, _ = _day_window(entries, 7)
    price = _unit_price(db, topic)
    return DemandSignalOut(
        id=topic.id,
        topic=topic.topic,
        normalizedKey=topic.normalized_key,
        keywords=list(topic.keywords or []),
        category=topic.category,
        format=topic.format,
        level=topic.level,
        budgetMin=topic.budget_min,
        budgetMax=topic.budget_max,
        suggestedPrice=price,
        currency=topic.currency,
        status=topic.status,
        asks=total_asks,
        waitlistCount=waitlist_count,
        potentialRevenue=waitlist_count * price,
        trendPct=_trend_pct(entries),
        spark=spark,
        linkedCourseId=topic.linked_course_id,
        waitlist=rows,
        createdAt=topic.created_at.isoformat(),
        updatedAt=topic.updated_at.isoformat(),
    )


def _daily_summary(db: Session) -> list[DemandDayOut]:
    today = utcnow().date()
    start = today - timedelta(days=13)
    buckets = {
        start + timedelta(days=offset): {"asks": 0, "waitlist": 0} for offset in range(14)
    }
    for entry in db.scalars(select(DemandEntry)):
        day = entry.created_at.date()
        if day in buckets:
            buckets[day]["asks"] += _ask_weight(entry)
            if entry.contact_id is not None:
                buckets[day]["waitlist"] += 1
    return [
        DemandDayOut(
            date=(start + timedelta(days=offset)).isoformat(),
            asks=buckets[start + timedelta(days=offset)]["asks"],
            waitlist=buckets[start + timedelta(days=offset)]["waitlist"],
        )
        for offset in range(14)
    ]


def demand_list_out(db: Session) -> DemandListResponse:
    topics = list_demand(db)
    rows = [_signal_out(db, topic) for topic in topics]
    by_status = {status: 0 for status in DEMAND_STATUSES}
    for row in rows:
        by_status[row.status] = by_status.get(row.status, 0) + 1
    return DemandListResponse(
        demand=rows,
        summary=DemandSummaryOut(
            totalTopics=len(rows),
            totalAsks=sum(row.asks for row in rows),
            totalWaitlist=sum(row.waitlistCount for row in rows),
            potentialRevenue=sum(row.potentialRevenue for row in rows),
            byStatus=by_status,
            daily=_daily_summary(db),
        ),
    )


def demand_detail_out(db: Session, topic: DemandTopic) -> DemandSignalOut:
    return _signal_out(db, topic)


def _topics_for_course(db: Session, course: Course) -> list[DemandTopic]:
    conditions = [DemandTopic.linked_course_id == course.id]
    if course.demand_id:
        conditions.append(DemandTopic.id == course.demand_id)
    return list(db.scalars(select(DemandTopic).where(or_(*conditions))))


def link_demand_to_course(db: Session, course: Course) -> None:
    """Link a newly created course to the demand topic it was built from.

    Raises 404 when the caller passes a stale `demandId` so a course never
    points at a topic that doesn't exist. Status starts at `building` for a
    draft and jumps to `live` when the course is created already published.
    """
    if not course.demand_id:
        return
    topic = db.get(DemandTopic, course.demand_id)
    if topic is None:
        raise ApiError(404, "NOT_FOUND", f"No demand signal with id {course.demand_id}")
    topic.linked_course_id = course.id
    topic.status = "live" if course.status == "Live" else "building"
    topic.updated_at = utcnow()


def sync_demand_for_course(db: Session, course: Course) -> None:
    """Reflect course publish state on any demand topic linked to it."""
    for topic in _topics_for_course(db, course):
        topic.linked_course_id = course.id
        if course.status == "Live":
            topic.status = "live"
        elif topic.status in ("detected", "considering"):
            topic.status = "building"
        topic.updated_at = utcnow()


def unlink_demand_from_course(db: Session, course: Course) -> None:
    """Detach a deleted course from its demand topic so it can be built again."""
    for topic in _topics_for_course(db, course):
        if topic.linked_course_id == course.id:
            topic.linked_course_id = None
        if topic.status in ("building", "live"):
            topic.status = "considering"
        topic.updated_at = utcnow()


def update_demand(db: Session, topic: DemandTopic, payload: DemandUpdateRequest) -> DemandTopic:
    if payload.status is not None:
        if payload.status not in DEMAND_STATUSES:
            raise ApiError(
                400,
                "VALIDATION_ERROR",
                f"status must be one of {', '.join(DEMAND_STATUSES)}",
            )
        topic.status = payload.status
    if payload.topic is not None:
        text = " ".join(payload.topic.split())
        if not text:
            raise ApiError(400, "VALIDATION_ERROR", "topic cannot be empty")
        key = normalize_topic(text)
        clash = db.scalar(
            select(DemandTopic).where(DemandTopic.normalized_key == key, DemandTopic.id != topic.id)
        )
        if clash is not None:
            raise ApiError(409, "CONFLICT", f"Demand already exists for topic {clash.topic}")
        topic.topic = text
        topic.normalized_key = key
        topic.keywords = sorted(topic_tokens(text))
        demand_tags.rename_demand_tag(db, topic.id, text)
    if payload.category is not None:
        topic.category = payload.category
    if payload.format is not None:
        topic.format = payload.format
    if payload.level is not None:
        topic.level = payload.level
    if payload.budgetMin is not None:
        topic.budget_min = payload.budgetMin
    if payload.budgetMax is not None:
        topic.budget_max = payload.budgetMax
    if payload.linkedCourseId is not None:
        course = db.get(Course, payload.linkedCourseId) if payload.linkedCourseId else None
        if payload.linkedCourseId and course is None:
            raise ApiError(404, "NOT_FOUND", f"No course with id {payload.linkedCourseId}")
        topic.linked_course_id = payload.linkedCourseId or None
    topic.updated_at = utcnow()
    db.commit()
    db.refresh(topic)
    return topic


def delete_demand(
    db: Session,
    topic: DemandTopic,
    *,
    config: Settings | None = None,
) -> str:
    tag = db.scalar(select(Tag).where(Tag.slug == demand_tag_slug(topic.id)))
    if tag is not None:
        if config is not None:
            from kflow_api.services.tag_sync import delete_tag

            delete_tag(db, config, tag_id=tag.id)
        else:
            tag_service.delete_tag(db, tag)
    db.execute(update(Course).where(Course.demand_id == topic.id).values(demand_id=None))
    db.execute(delete(DemandEntry).where(DemandEntry.topic_id == topic.id))
    db.delete(topic)
    db.commit()
    return topic.id
