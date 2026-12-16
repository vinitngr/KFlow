"""Demand radar: capture from Kipps and manage from the dashboard.

Two tables: `demand_topics` (one row per wanted topic) and `demand_entries`
(one row per ask, optionally linked to a `contacts` row by phone). Matching
and merge rules live in `kflow_core.demand`.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from kflow_core import (
    DEMAND_STATUSES,
    MATCH_THRESHOLD,
    candidate_score,
    demand_tag_name,
    demand_tag_slug,
    merge_entry_fields,
    normalize_phone,
    normalize_topic,
    topic_match_score,
    topic_tokens,
)
from kflow_db import (
    Contact,
    ContactTag,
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
    ToolDemandMatchedCourseOut,
    ToolDemandRequest,
    ToolDemandResponse,
)
from kflow_api.services import contacts as contact_service
from kflow_api.services import tags as tag_service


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


def _course_matches(course: Course, topic: str) -> float:
    tokens = topic_tokens(topic)
    title_score = topic_match_score(course.title, topic)
    tag_score = 0.0
    for tag in course.tags or []:
        tag_tokens = topic_tokens(str(tag))
        if tag_tokens & tokens:
            tag_score = max(tag_score, len(tag_tokens & tokens) / max(len(tokens), 1))
    return max(title_score, tag_score)


def _matching_course(db: Session, topic: str) -> Course | None:
    best: tuple[float, Course] | None = None
    for course in db.scalars(select(Course)):
        score = _course_matches(course, topic)
        if score < MATCH_THRESHOLD:
            continue
        adjusted = score + (0.05 if course.status == "Live" else 0.0)
        if best is None or adjusted > best[0]:
            best = (adjusted, course)
    return best[1] if best else None


def _matched_course_out(course: Course) -> ToolDemandMatchedCourseOut:
    return ToolDemandMatchedCourseOut(
        id=course.id,
        title=course.title,
        status=course.status,
        price=course.price,
        mode=course.mode,
        tags=list(course.tags or []),
    )


def _find_topic_for_topic(
    db: Session,
    topic: str,
    *,
    preferred_mode: str | None,
    level: str | None,
) -> DemandTopic | None:
    key = normalize_topic(topic)
    exact = db.scalar(select(DemandTopic).where(DemandTopic.normalized_key == key))
    if exact is not None:
        return exact
    best: tuple[float, DemandTopic] | None = None
    for candidate in db.scalars(select(DemandTopic)):
        topic_score = topic_match_score(candidate.topic, topic)
        if topic_score < MATCH_THRESHOLD:
            continue
        score = candidate_score(
            topic_score,
            existing_format=candidate.format,
            incoming_format=preferred_mode,
            existing_level=candidate.level,
            incoming_level=level,
        )
        if best is None or score > best[0]:
            best = (score, candidate)
    return best[1] if best else None


def _contact_for_phone(db: Session, phone: str | None) -> Contact | None:
    """Map a provided phone to the shared contacts table, creating a minimal
    waitlist lead when it does not exist yet. Name/email are never taken from
    the agent — they come from contacts once known."""
    canonical = normalize_phone(phone or "")
    if not canonical:
        return None
    contact = contact_service.find_contact_by_phone(db, canonical)
    if contact is not None:
        if contact.phone != canonical:
            contact.phone = canonical
        return contact
    contact = Contact(
        name=contact_service.display_name_for_phone(canonical),
        phone=canonical,
        source="waitlist",
    )
    db.add(contact)
    db.flush()
    return contact


def _ensure_demand_tag(db: Session, topic: DemandTopic) -> Tag:
    return tag_service.ensure_tag(
        db,
        slug=demand_tag_slug(topic.id),
        name=demand_tag_name(topic.topic),
        type="wishlist",
    )


def _assign_entry_tag(db: Session, topic: DemandTopic, entry: DemandEntry) -> None:
    if entry.contact_id is None:
        return
    tag = _ensure_demand_tag(db, topic)
    tag_service.assign_tag(
        db,
        contact_id=entry.contact_id,
        tag_id=tag.id,
        source_type="wishlist",
        source_id=entry.id,
    )


def _merge_budget(topic: DemandTopic, min_value: int | None, max_value: int | None) -> None:
    if min_value is not None:
        topic.budget_min = min_value if topic.budget_min is None else min(topic.budget_min, min_value)
    if max_value is not None:
        topic.budget_max = max_value if topic.budget_max is None else max(topic.budget_max, max_value)


def _entries_for_topic(db: Session, topic_id: str) -> list[DemandEntry]:
    return list(
        db.scalars(
            select(DemandEntry)
            .where(DemandEntry.topic_id == topic_id)
            .order_by(DemandEntry.created_at.desc(), DemandEntry.id)
        )
    )


def _entry_counts(db: Session, topic_id: str) -> tuple[int, int]:
    asks = db.scalar(
        select(func.count()).select_from(DemandEntry).where(DemandEntry.topic_id == topic_id)
    ) or 0
    waitlist = db.scalar(
        select(func.count())
        .select_from(DemandEntry)
        .where(DemandEntry.topic_id == topic_id, DemandEntry.contact_id.is_not(None))
    ) or 0
    return int(asks), int(waitlist)


def _unit_price(db: Session, topic: DemandTopic) -> int:
    if topic.linked_course_id:
        course = db.get(Course, topic.linked_course_id)
        if course is not None and course.price:
            return course.price
    if topic.budget_min is not None and topic.budget_max is not None:
        return (topic.budget_min + topic.budget_max) // 2
    return topic.budget_max or topic.budget_min or 0


def record_demand(
    db: Session,
    payload: ToolDemandRequest,
    *,
    conversation_phone: str | None,
    config: Settings | None = None,
) -> ToolDemandResponse:
    """Capture an unmet-course ask from Kipps. If a matching live course
    exists the agent is told about it and no demand row is written."""
    topic_text = " ".join(payload.topic.split())
    raw_phone = (payload.phone or conversation_phone or "").strip()
    phone = normalize_phone(raw_phone) if raw_phone else None

    course = _matching_course(db, topic_text)
    if course is not None and course.status == "Live":
        return ToolDemandResponse(
            action="matched_course",
            topic=topic_text,
            matchedCourse=_matched_course_out(course),
            summary=f"A live course already matches: {course.title}. Offer it instead of a waitlist.",
        )

    topic = _find_topic_for_topic(
        db, topic_text, preferred_mode=payload.preferredMode, level=payload.level
    )
    created_topic = topic is None
    if topic is None:
        topic = DemandTopic(
            topic=topic_text,
            normalized_key=normalize_topic(topic_text),
            keywords=sorted(topic_tokens(topic_text)),
            category="General",
        )
        db.add(topic)
        db.flush()
    else:
        merged_keywords = set(topic.keywords or []) | topic_tokens(topic_text)
        if merged_keywords != set(topic.keywords or []):
            topic.keywords = sorted(merged_keywords)

    if course is not None and topic.linked_course_id is None:
        topic.linked_course_id = course.id
        if topic.status == "detected":
            topic.status = "building"

    if payload.preferredMode:
        topic.format = payload.preferredMode.strip()
    if payload.level:
        topic.level = payload.level.strip()
    _merge_budget(topic, payload.budgetMin, payload.budgetMax)

    contact = _contact_for_phone(db, phone)
    incoming = {
        "format": payload.preferredMode,
        "level": payload.level,
        "budget_min": payload.budgetMin,
        "budget_max": payload.budgetMax,
        "notes": payload.notes,
        "asked_topic": topic_text,
        "source": (payload.source or "kipps").strip() or "kipps",
        "conversation_id": payload.conversationId,
    }
    now = utcnow()
    existing = (
        db.scalar(
            select(DemandEntry).where(DemandEntry.topic_id == topic.id, DemandEntry.phone == phone)
        )
        if phone
        else None
    )
    if existing is not None:
        existing_fields = {key: getattr(existing, key) for key in incoming}
        merged, changed = merge_entry_fields(existing_fields, incoming)
        for key, value in merged.items():
            setattr(existing, key, value)
        if contact is not None and existing.contact_id is None:
            existing.contact_id = contact.id
            changed = True
        if changed:
            existing.updated_at = now
        entry = existing
        added = False
        updated = changed
    else:
        entry = DemandEntry(
            topic_id=topic.id,
            contact_id=contact.id if contact else None,
            phone=phone,
            created_at=now,
            updated_at=now,
            **incoming,
        )
        db.add(entry)
        db.flush()
        added = True
        updated = False

    _assign_entry_tag(db, topic, entry)
    topic.updated_at = now
    db.commit()
    db.refresh(topic)
    if contact is not None and config is not None:
        from kflow_api.services.tag_sync import push_contact_tags

        push_contact_tags(db, config, contact.id)
    asks, waitlist_count = _entry_counts(db, topic.id)

    if created_topic:
        action = "created"
    elif added:
        action = "merged"
    elif updated:
        action = "updated"
    else:
        action = "existing"
    if added or updated:
        summary = (
            f"Recorded demand for {topic.topic} ({asks} asks, {waitlist_count} on waitlist)."
        )
    else:
        summary = f"Demand for {topic.topic} already exists; no duplicate added."
    if course is not None:
        summary += f" A draft course exists: {course.title}."
    return ToolDemandResponse(
        action=action,
        demandId=topic.id,
        topic=topic.topic,
        status=topic.status,
        asks=asks,
        waitlistCount=waitlist_count,
        addedToWaitlist=bool(contact) and (added or updated),
        matchedCourse=_matched_course_out(course) if course is not None else None,
        summary=summary,
    )


def _day_window(entries: list[DemandEntry], days: int) -> tuple[list[int], int | None]:
    """Count entries per UTC day for the last `days` days (oldest first)."""
    today = utcnow().date()
    start = today - timedelta(days=days - 1)
    buckets = {start + timedelta(days=offset): 0 for offset in range(days)}
    for entry in entries:
        day = entry.created_at.date()
        if day in buckets:
            buckets[day] += 1
    return [buckets[start + timedelta(days=offset)] for offset in range(days)], None


def _trend_pct(entries: list[DemandEntry]) -> int:
    today = utcnow().date()
    recent_start = today - timedelta(days=6)
    previous_start = today - timedelta(days=13)
    recent = 0
    previous = 0
    for entry in entries:
        day = entry.created_at.date()
        if day >= recent_start:
            recent += 1
        elif day >= previous_start:
            previous += 1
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
        createdAt=entry.created_at.isoformat(),
        updatedAt=entry.updated_at.isoformat(),
    )


def _signal_out(db: Session, topic: DemandTopic) -> DemandSignalOut:
    entries = _entries_for_topic(db, topic.id)
    rows = [_entry_out(db, entry) for entry in entries]
    waitlist_count = sum(1 for row in rows if row.contactId is not None)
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
        asks=len(rows),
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
            buckets[day]["asks"] += 1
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
        tag = db.scalar(select(Tag).where(Tag.slug == demand_tag_slug(topic.id)))
        if tag is not None:
            tag.name = demand_tag_name(text)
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
    db.execute(delete(DemandEntry).where(DemandEntry.topic_id == topic.id))
    db.delete(topic)
    db.commit()
    return topic.id


def backfill_demand_tags(db: Session) -> int:
    """Attach the wishlist tag to existing demand entries (idempotent)."""
    assigned = 0
    topics = list(db.scalars(select(DemandTopic).order_by(DemandTopic.created_at, DemandTopic.id)))
    for topic in topics:
        tag = _ensure_demand_tag(db, topic)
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
                assigned += 1
    db.commit()
    return assigned
