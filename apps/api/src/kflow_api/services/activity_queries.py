"""Read and serialize activity rows for the admin feed."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import cast

from pydantic import JsonValue
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from kflow_db import DEFAULT_ORG_ID, ActivityEvent, Contact
from kflow_api.schemas.activity import ActivityActorOut, ActivityEventOut, ActivitySubjectOut


ContactDisplay = dict[str, str | None]


def event_out(
    event: ActivityEvent,
    contacts: Mapping[str, ContactDisplay] | None = None,
) -> ActivityEventOut:
    meta = dict(event.meta or {})
    contact_id = meta.get("contactId")
    if contacts is not None and isinstance(contact_id, str) and contact_id in contacts:
        meta["contact"] = contacts[contact_id]
        del meta["contactId"]

    return ActivityEventOut(
        id=event.id,
        type=event.type,
        category=event.category,
        severity=event.severity,
        summary=event.summary,
        actor=ActivityActorOut(
            type=event.actor_type,
            id=event.actor_id,
            name=event.actor_name,
            email=event.actor_email,
            role=event.actor_role,
            hue=event.actor_hue,
        ),
        subject=ActivitySubjectOut(
            type=event.subject_type,
            id=event.subject_id,
            label=event.subject_label,
        ),
        meta=cast(dict[str, JsonValue], meta),
        count=event.count,
        firstAt=event.created_at,
        lastAt=event.last_at,
    )


def contacts_for_events(
    db: Session, events: Sequence[ActivityEvent]
) -> dict[str, ContactDisplay]:
    contact_ids: set[str] = set()
    for event in events:
        meta = event.meta
        if isinstance(meta, dict):
            contact_id = meta.get("contactId")
            if isinstance(contact_id, str) and contact_id:
                contact_ids.add(contact_id)
    if not contact_ids:
        return {}

    rows = db.execute(
        select(Contact.id, Contact.name, Contact.phone).where(
            Contact.org_id == DEFAULT_ORG_ID,
            Contact.id.in_(contact_ids),
        )
    )
    return {row.id: {"name": row.name, "phone": row.phone} for row in rows}


def list_events(
    db: Session,
    *,
    category: str | None = None,
    event_type: str | None = None,
    actor_id: str | None = None,
    subject_type: str | None = None,
    subject_id: str | None = None,
    q: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[ActivityEvent], int]:
    conditions = [ActivityEvent.org_id == DEFAULT_ORG_ID]
    if category:
        conditions.append(ActivityEvent.category == category)
    if event_type:
        conditions.append(ActivityEvent.type == event_type)
    if actor_id:
        conditions.append(ActivityEvent.actor_id == actor_id)
    if subject_type:
        conditions.append(ActivityEvent.subject_type == subject_type)
    if subject_id:
        conditions.append(ActivityEvent.subject_id == subject_id)
    if q:
        pattern = f"%{q.strip()}%"
        conditions.append(
            or_(ActivityEvent.summary.ilike(pattern), ActivityEvent.subject_label.ilike(pattern))
        )
    if since is not None:
        conditions.append(ActivityEvent.last_at >= since)
    if until is not None:
        conditions.append(ActivityEvent.last_at <= until)
    total = int(
        db.scalar(select(func.count()).select_from(ActivityEvent).where(*conditions)) or 0
    )
    rows = list(
        db.scalars(
            select(ActivityEvent)
            .where(*conditions)
            .order_by(ActivityEvent.last_at.desc(), ActivityEvent.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return rows, total


def list_actors(db: Session) -> list[ActivityActorOut]:
    """Return internal team actors that have appeared in the audit feed."""
    rows = db.execute(
        select(
            ActivityEvent.actor_id,
            ActivityEvent.actor_name,
            ActivityEvent.actor_email,
            ActivityEvent.actor_role,
            ActivityEvent.actor_hue,
        )
        .where(
            ActivityEvent.org_id == DEFAULT_ORG_ID,
            ActivityEvent.actor_type == "team",
            ActivityEvent.actor_id.is_not(None),
        )
        .order_by(ActivityEvent.last_at.desc(), ActivityEvent.id.desc())
    )
    # Audit rows snapshot actor details at write time; keep only the latest snapshot per actor.
    latest: dict[str, ActivityActorOut] = {}
    for row in rows:
        if row.actor_id not in latest:
            latest[row.actor_id] = ActivityActorOut(
                type="team", id=row.actor_id, name=row.actor_name,
                email=row.actor_email, role=row.actor_role, hue=row.actor_hue,
            )
    return sorted(latest.values(), key=lambda actor: (actor.name or "", actor.email or ""))
