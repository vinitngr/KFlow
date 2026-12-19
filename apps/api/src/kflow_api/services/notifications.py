"""Reusable notification inbox access."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_db import Escalation, MemberNotification, utcnow
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.escalations import NotificationOut
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.team import can_manage


def _escalations_for(db: Session, rows: list[MemberNotification]) -> dict[str, Escalation]:
    ids = {row.subject_id for row in rows if row.kind == "escalation" and row.subject_id}
    if not ids:
        return {}
    return {row.id: row for row in db.scalars(select(Escalation).where(Escalation.id.in_(ids)))}


def _out(
    row: MemberNotification,
    escalation: Escalation | None,
    viewer: AuthenticatedUser,
) -> NotificationOut:
    status = escalation.status if escalation else None
    can_resolve = bool(
        escalation
        and status != "resolved"
        and (can_manage(viewer) or escalation.assigned_user_id == viewer.id)
    )
    return NotificationOut(
        id=row.id,
        kind=row.kind,
        title=row.title,
        body=row.body,
        targetUrl=row.target_url,
        subjectId=row.subject_id,
        createdAt=row.created_at,
        readAt=row.read_at,
        escalationStatus=status,
        canResolve=can_resolve,
    )


def _out_rows(
    db: Session, rows: list[MemberNotification], viewer: AuthenticatedUser
) -> list[NotificationOut]:
    escalations = _escalations_for(db, rows)
    return [_out(row, escalations.get(row.subject_id or ""), viewer) for row in rows]


def list_notifications(
    db: Session, viewer: AuthenticatedUser, after_id: int = 0
) -> list[NotificationOut]:
    stmt = select(MemberNotification).where(
        MemberNotification.user_id == viewer.id, MemberNotification.id > after_id,
    ).order_by(MemberNotification.id.desc()).limit(50)
    return _out_rows(db, list(db.scalars(stmt)), viewer)


def notifications_after(
    db: Session, viewer: AuthenticatedUser, after_id: int
) -> list[NotificationOut]:
    stmt = select(MemberNotification).where(
        MemberNotification.user_id == viewer.id, MemberNotification.id > after_id,
    ).order_by(MemberNotification.id).limit(50)
    return _out_rows(db, list(db.scalars(stmt)), viewer)


def mark_read(db: Session, notification_id: int, viewer: AuthenticatedUser) -> NotificationOut:
    row = db.get(MemberNotification, notification_id)
    if row is None or row.user_id != viewer.id:
        raise ApiError(404, "NOT_FOUND", "Notification not found")
    if row.read_at is None:
        row.read_at = utcnow()
        db.commit()
    escalations = _escalations_for(db, [row])
    return _out(row, escalations.get(row.subject_id or ""), viewer)


def mark_escalation_read(db: Session, escalation_id: str, user_id: str) -> None:
    """Mark a member's inbox rows for one escalation read after email action."""
    rows = list(
        db.scalars(
            select(MemberNotification).where(
                MemberNotification.user_id == user_id,
                MemberNotification.kind == "escalation",
                MemberNotification.subject_id == escalation_id,
                MemberNotification.read_at.is_(None),
            )
        )
    )
    if not rows:
        return
    now = utcnow()
    for row in rows:
        row.read_at = now
    db.commit()
