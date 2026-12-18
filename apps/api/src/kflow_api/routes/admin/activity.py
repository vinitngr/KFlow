"""Admin activity / audit feed (read-only, admins only)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from kflow_api.plugins.dependencies import get_db, require_admin
from kflow_api.schemas.activity import ActivityActorListResponse, ActivityListResponse
from kflow_api.services.activity_queries import (
    contacts_for_events,
    event_out,
    list_actors,
    list_events,
)
from kflow_api.services.auth import AuthenticatedUser

router = APIRouter(tags=["activity"])


@router.get("/activity/actors", response_model=ActivityActorListResponse)
def activity_actors(
    viewer: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ActivityActorListResponse:
    return ActivityActorListResponse(actors=list_actors(db))


@router.get("/activity", response_model=ActivityListResponse)
def list_activity(
    category: str | None = Query(default=None, max_length=32),
    event_type: str | None = Query(default=None, alias="type", max_length=64),
    who: str | None = Query(default=None, max_length=36),
    actor_id: str | None = Query(default=None, alias="actorId", max_length=36),
    subject_type: str | None = Query(default=None, alias="subjectType", max_length=40),
    subject_id: str | None = Query(default=None, alias="subjectId", max_length=64),
    q: str | None = Query(default=None, max_length=120),
    since: datetime | None = Query(default=None),
    until: datetime | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    viewer: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ActivityListResponse:
    """Newest activity first. Compressed events carry `count` and `lastAt`."""
    rows, total = list_events(
        db,
        category=category,
        event_type=event_type,
        actor_id=who or actor_id,
        subject_type=subject_type,
        subject_id=subject_id,
        q=q,
        since=since,
        until=until,
        limit=limit,
        offset=offset,
    )
    contacts = contacts_for_events(db, rows)
    return ActivityListResponse(
        events=[event_out(row, contacts) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
