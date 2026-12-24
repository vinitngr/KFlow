"""Capture unmet-course asks from Kipps into demand topics and waitlists."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from kflow_core import (
    MATCH_THRESHOLD,
    candidate_score,
    merge_entry_fields,
    merge_interest_level,
    normalize_phone,
    normalize_topic,
    topic_match_score,
    topic_tokens,
)
from kflow_db import Contact, Course, DemandEntry, DemandTopic, utcnow

from kflow_api.config import Settings
from kflow_api.schemas.demand import (
    ToolDemandMatchedCourseOut,
    ToolDemandRequest,
    ToolDemandResponse,
)
from kflow_api.services import contacts as contact_service
from kflow_api.services import demand_tags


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


def _merge_budget(topic: DemandTopic, min_value: int | None, max_value: int | None) -> None:
    if min_value is not None:
        topic.budget_min = min_value if topic.budget_min is None else min(topic.budget_min, min_value)
    if max_value is not None:
        topic.budget_max = max_value if topic.budget_max is None else max(topic.budget_max, max_value)


def _entry_counts(db: Session, topic_id: str) -> tuple[int, int]:
    """Total asks sums each learner's repeat count; waitlist is unique
    contacts so a learner asking three times counts once as a person."""
    asks = db.scalar(
        select(func.coalesce(func.sum(DemandEntry.ask_count), 0)).where(
            DemandEntry.topic_id == topic_id
        )
    ) or 0
    waitlist = db.scalar(
        select(func.count())
        .select_from(DemandEntry)
        .where(DemandEntry.topic_id == topic_id, DemandEntry.contact_id.is_not(None))
    ) or 0
    return int(asks), int(waitlist)


def record_demand(
    db: Session,
    payload: ToolDemandRequest,
    *,
    conversation_phone: str | None,
    config: Settings | None = None,
    recorded_at: datetime | None = None,
) -> ToolDemandResponse:
    """Capture an unmet-course ask from Kipps. If a matching live course
    exists the agent is told about it and no demand row is written."""
    topic_text = " ".join(payload.topic.split())
    # Conversation identity (middleware header) wins; the agent's `phone`
    # argument is the prompt-injected fallback. No phone still saves an
    # anonymous demand.
    raw_phone = (conversation_phone or payload.phone or "").strip()
    phone = normalize_phone(raw_phone) if raw_phone else None

    course = _matching_course(db, topic_text)
    if course is not None and course.status == "Live":
        return ToolDemandResponse(
            action="matched_course",
            topic=topic_text,
            askCount=0,
            matchedCourse=_matched_course_out(course),
            summary=f"A live course already matches: {course.title}. Offer it instead of a waitlist.",
        )

    topic = _find_topic_for_topic(
        db, topic_text, preferred_mode=payload.preferredMode, level=payload.level
    )
    created_topic = topic is None
    now = recorded_at or utcnow()
    if topic is None:
        topic = DemandTopic(
            topic=topic_text,
            normalized_key=normalize_topic(topic_text),
            keywords=sorted(topic_tokens(topic_text)),
            category="General",
            created_at=now,
            updated_at=now,
        )
        db.add(topic)
        db.flush()
        from kflow_api.services.activity import KIPPS_ACTOR, record_activity

        record_activity(db, type="demand.created", summary=f'New course demand: {topic.topic}',
                        actor=KIPPS_ACTOR, subject_type="demand", subject_id=topic.id,
                        subject_label=topic.topic)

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
    existing = (
        db.scalar(
            select(DemandEntry).where(DemandEntry.topic_id == topic.id, DemandEntry.phone == phone)
        )
        if phone
        else None
    )
    if existing is not None:
        existing_fields = {key: getattr(existing, key) for key in incoming}
        merged, _ = merge_entry_fields(existing_fields, incoming)
        for key, value in merged.items():
            setattr(existing, key, value)
        # Every call is a fresh ask, even for the same learner+topic from a
        # new session: keep one row per user and bump its frequency instead.
        existing.ask_count = (existing.ask_count or 1) + 1
        existing.interest_level = merge_interest_level(
            existing.interest_level, payload.interestLevel
        )
        if contact is not None and existing.contact_id is None:
            existing.contact_id = contact.id
        existing.updated_at = now
        entry = existing
        added = False
        updated = True
    else:
        entry = DemandEntry(
            topic_id=topic.id,
            contact_id=contact.id if contact else None,
            phone=phone,
            ask_count=1,
            interest_level=merge_interest_level(None, payload.interestLevel),
            created_at=now,
            updated_at=now,
            **incoming,
        )
        db.add(entry)
        db.flush()
        added = True
        updated = False

    demand_tags.assign_entry_tag(db, topic, entry)
    topic.updated_at = now
    db.commit()
    db.refresh(topic)
    if contact is not None and config is not None:
        from kflow_api.services.background import dispatch
        from kflow_api.services.tag_sync import sync_contact_tags_task

        dispatch(sync_contact_tags_task, db, config, contact.id)
    asks, waitlist_count = _entry_counts(db, topic.id)

    if created_topic:
        action = "created"
    elif added:
        action = "merged"
    elif updated:
        action = "updated"
    else:
        action = "existing"
    if entry.ask_count > 1:
        summary = f'Noted — saved "{topic.topic}" again (asked {entry.ask_count} times).'
    elif contact is not None:
        summary = f'Noted — added to the waitlist for "{topic.topic}".'
    else:
        summary = f'Noted — recorded demand for "{topic.topic}".'
    if course is not None:
        summary += f' A draft course exists: "{course.title}".'
    return ToolDemandResponse(
        action=action,
        demandId=topic.id,
        topic=topic.topic,
        status=topic.status,
        asks=asks,
        askCount=entry.ask_count,
        interestLevel=entry.interest_level,
        waitlistCount=waitlist_count,
        addedToWaitlist=contact is not None,
        matchedCourse=_matched_course_out(course) if course is not None else None,
        summary=summary,
    )
