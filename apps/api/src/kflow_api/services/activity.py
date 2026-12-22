"""Internal activity / audit feed: the one place that records and reads events.

Every module records through `record_activity` instead of writing rows by
itself, so the event catalog, actor snapshot, metadata typing and compression
rules stay in one place. See `docs/activity.md` for the taxonomy and meta shapes.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any, cast

from pydantic import JsonValue
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from kflow_db import DEFAULT_ORG_ID, ActivityEvent, WorkspaceSettings, utcnow

from kflow_api.schemas.activity import (
    ActivityActorOut,
    ActivityEventOut,
    ActivitySubjectOut,
)

if TYPE_CHECKING:
    from kflow_api.services.auth import AuthenticatedUser
    from kflow_db import ApiKey, User

# At most this many field names / change entries survive compression on one row.
MAX_TRACKED_FIELDS = 24


@dataclass(frozen=True)
class ActorRef:
    """Snapshot of who caused an event. Never a FK: history survives removals."""

    type: str = "system"
    id: str | None = None
    name: str | None = None
    email: str | None = None
    role: str | None = None
    hue: str | None = None


SYSTEM_ACTOR = ActorRef(type="system", name="System")
KIPPS_ACTOR = ActorRef(type="kipps", name="Kipps AI")


@dataclass(frozen=True)
class EventSpec:
    category: str
    severity: str = "info"
    coalesce_minutes: int = 0


# The catalog includes active event types; docs/activity.md distinguishes those
# with producers from reserved types awaiting their feature implementations.
EVENT_SPECS: dict[str, EventSpec] = {
    # auth
    "tool.failed": EventSpec("tools", "error", coalesce_minutes=10),
    "auth.login": EventSpec("auth"),
    "auth.logout": EventSpec("auth"),
    "auth.password_changed": EventSpec("auth"),
    "auth.password_reset": EventSpec("auth", "warning"),
    "auth.workspace_claimed": EventSpec("auth"),
    # team
    "team.invited": EventSpec("team"),
    "team.member_updated": EventSpec("team", coalesce_minutes=10),
    "team.member_removed": EventSpec("team", "warning"),
    "team.invite_resent": EventSpec("team"),
    "team.member_activated": EventSpec("team"),
    # Deliberately not coalesced: away/back transitions are an ops timeline.
    "team.availability_changed": EventSpec("team"),
    # settings
    "settings.updated": EventSpec("settings", coalesce_minutes=10),
    "settings.logo_updated": EventSpec("settings"),
    "settings.logo_removed": EventSpec("settings"),
    "settings.api_key_created": EventSpec("settings"),
    "settings.api_key_revoked": EventSpec("settings", "warning"),
    # courses
    "course.created": EventSpec("courses"),
    "course.updated": EventSpec("courses", coalesce_minutes=10),
    "course.published": EventSpec("courses"),
    "course.deleted": EventSpec("courses", "warning"),
    "batch.created": EventSpec("courses"),
    "batch.updated": EventSpec("courses", coalesce_minutes=10),
    "batch.holiday_added": EventSpec("courses"),
    "batch.holiday_removed": EventSpec("courses"),
    "demo.joiner_registered": EventSpec("courses"),
    "demo.joiner_decided": EventSpec("courses"),
    # enrollments
    "enrollment.created": EventSpec("enrollments"),
    "enrollment.dropped": EventSpec("enrollments", "warning"),
    "enrollment.batch_assigned": EventSpec("enrollments"),
    # payments
    "order.created": EventSpec("payments"),
    "order.cancelled": EventSpec("payments", "warning"),
    "order.swept": EventSpec("payments", "warning"),
    "payment.paid": EventSpec("payments"),
    # refunds
    "refund.created": EventSpec("refunds"),
    "refund.claimed": EventSpec("refunds"),
    "refund.released": EventSpec("refunds"),
    "refund.verified": EventSpec("refunds"),
    "refund.approved": EventSpec("refunds"),
    "refund.declined": EventSpec("refunds", "warning"),
    "refund.completed": EventSpec("refunds"),
    "refund.review_requested": EventSpec("refunds", "warning"),
    # demand
    "demand.created": EventSpec("demand"),
    "demand.updated": EventSpec("demand", coalesce_minutes=10),
    "demand.deleted": EventSpec("demand", "warning"),
    "escalation.created": EventSpec("operations", "warning"),
    "escalation.picked_up": EventSpec("operations"),
    "escalation.resolved": EventSpec("operations"),
    "escalation.email_failed": EventSpec("operations", "warning"),
    # internal reports from the agent (tool/report_internal_issue)
    "internal.issue_reported": EventSpec("operations", "warning"),
}

ACTIVITY_SETTING_KEYS = {
    "team": "logTeam",
    "courses": "logCourses",
    "enrollments": "logEnrollments",
    "payments": "logPayments",
    "refunds": "logRefunds",
    "demand": "logDemand",
    "tools": "logTools",
    "operations": "logOperations",
}


def _activity_enabled(db: Session, category: str) -> bool:
    """Apply category preferences at the single activity write boundary."""
    key = ACTIVITY_SETTING_KEYS.get(category)
    if key is None:  # auth and settings are always retained for auditability.
        return True
    row = db.scalar(select(WorkspaceSettings).where(WorkspaceSettings.org_id == DEFAULT_ORG_ID))
    values = (row.extra or {}).get("activityLogging") if row else None
    return bool(values.get(key, True)) if isinstance(values, dict) else True


def actor_from_user(user: AuthenticatedUser | User) -> ActorRef:
    """Turn a signed-in internal teammate (or DB user) into an actor snapshot."""
    return ActorRef(
        type="team",
        id=getattr(user, "id", None),
        name=getattr(user, "name", None),
        email=getattr(user, "email", None),
        role=getattr(user, "role", None),
        hue=getattr(user, "hue", None),
    )


def actor_from_api_key(key: ApiKey) -> ActorRef:
    """Snapshot the configured identity of an authenticated integration key."""
    return ActorRef(type="api_key", id=key.id, name=key.name)


def actor_from_id(db: Session, user_id: str | None) -> ActorRef:
    from kflow_db import User

    user = db.get(User, user_id) if user_id else None
    return actor_from_user(user) if user else ActorRef(type="team", id=user_id)


def _jsonable(value: Any) -> Any:
    """Keep stored meta valid JSON; dates become ISO strings, unknown -> str."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {
            str(key): "[redacted]" if any(part in str(key).lower() for part in
                ("password", "secret", "token", "authorization", "cookie")) else _jsonable(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(item) for item in value]
    return str(value)


def _merge_meta(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    """Compress a repeated action into one row: merge change maps, cap growth."""
    merged = {**existing, **incoming}
    if isinstance(existing.get("changedFields"), list) or isinstance(incoming.get("changedFields"), list):
        fields: list[str] = []
        for value in (existing.get("changedFields") or []) + (incoming.get("changedFields") or []):
            if value not in fields:
                fields.append(value)
        merged["changedFields"] = fields[:MAX_TRACKED_FIELDS]
    if isinstance(existing.get("changes"), dict) and isinstance(incoming.get("changes"), dict):
        changes = {**existing["changes"], **incoming["changes"]}
        for field in existing["changes"].keys() & incoming["changes"].keys():
            previous, latest = existing["changes"][field], incoming["changes"][field]
            if isinstance(previous, dict) and isinstance(latest, dict):
                changes[field] = {**latest, "from": previous.get("from")}

        if len(changes) > MAX_TRACKED_FIELDS:
            changes = dict(list(changes.items())[-MAX_TRACKED_FIELDS:])
        merged["changes"] = changes
    return merged


def _coalesce_target(
    db: Session,
    *,
    event_type: str,
    coalesce_key: str,
    actor: ActorRef,
    since: datetime,
) -> ActivityEvent | None:
    stmt = select(ActivityEvent).where(
        ActivityEvent.org_id == DEFAULT_ORG_ID,
        ActivityEvent.type == event_type,
        ActivityEvent.actor_type == actor.type,
        ActivityEvent.created_at >= since,
        ActivityEvent.coalesce_key == coalesce_key,
        ActivityEvent.last_at >= since,
    )
    if actor.id is None:
        stmt = stmt.where(ActivityEvent.actor_id.is_(None))
    else:
        stmt = stmt.where(ActivityEvent.actor_id == actor.id)
    return db.scalar(stmt.order_by(ActivityEvent.last_at.desc()).limit(1))


def record_activity(
    db: Session,
    *,
    type: str,
    summary: str,
    actor: ActorRef | None = None,
    subject_type: str | None = None,
    subject_id: str | None = None,
    subject_label: str | None = None,
    meta: Mapping[str, Any] | None = None,
    severity: str | None = None,
    coalesce_key: str | None = None,
    commit: bool = False,
) -> ActivityEvent:
    """Record one activity event (or fold it into a recent matching one).

    Does not commit by default so callers record inside the same transaction as
    the business change. Pass `commit=True` when recording after a service has
    already committed. Unknown event types are a programming error.
    """
    spec = EVENT_SPECS.get(type)
    if spec is None:
        raise ValueError(f"Unknown activity event type: {type}")
    if not _activity_enabled(db, spec.category):
        return None  # type: ignore[return-value]
    actor = actor or SYSTEM_ACTOR
    now = utcnow()
    event_severity = severity or spec.severity
    clean_meta = _jsonable(dict(meta or {}))
    if not isinstance(clean_meta, dict):  # defensive: meta is always a mapping
        clean_meta = {}

    event: ActivityEvent | None = None
    key = coalesce_key or f"{type}:{subject_type or ''}:{subject_id or ''}"
    if spec.coalesce_minutes > 0:
        since = now - timedelta(minutes=spec.coalesce_minutes)
        existing = _coalesce_target(
            db, event_type=type, coalesce_key=key, actor=actor, since=since
        )
        if existing is not None:
            existing.meta = _merge_meta(dict(existing.meta or {}), clean_meta)
            existing.count = (existing.count or 1) + 1
            existing.last_at = now
            existing.summary = summary
            existing.severity = event_severity
            existing.coalesce_key = key
            if subject_label is not None:
                existing.subject_label = subject_label
            existing.actor_name = actor.name
            existing.actor_email = actor.email
            existing.actor_role = actor.role
            existing.actor_hue = actor.hue
            event = existing

    if event is None:
        event = ActivityEvent(
            type=type,
            category=spec.category,
            severity=event_severity,
            summary=summary,
            actor_type=actor.type,
            actor_id=actor.id,
            actor_name=actor.name,
            actor_email=actor.email,
            actor_role=actor.role,
            actor_hue=actor.hue,
            subject_type=subject_type,
            subject_id=subject_id,
            subject_label=subject_label,
            meta=clean_meta,
            count=1,
            coalesce_key=key,
            created_at=now,
            last_at=now,
        )
        db.add(event)

    db.flush()
    if commit:
        db.commit()
        db.refresh(event)
    return event



# Preserve the service-level import path for focused tests and existing callers.
from kflow_api.services.activity_queries import event_out, list_events  # noqa: E402
