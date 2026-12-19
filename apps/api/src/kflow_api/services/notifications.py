"""Reusable notification inbox access."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_db import MemberNotification, utcnow
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.escalations import NotificationOut


def notification_out(row: MemberNotification) -> NotificationOut:
    return NotificationOut(
        id=row.id, kind=row.kind, title=row.title, body=row.body,
        targetUrl=row.target_url, subjectId=row.subject_id,
        createdAt=row.created_at, readAt=row.read_at,
    )


def list_notifications(db: Session, user_id: str, after_id: int = 0) -> list[NotificationOut]:
    stmt = select(MemberNotification).where(
        MemberNotification.user_id == user_id, MemberNotification.id > after_id,
    ).order_by(MemberNotification.id.desc()).limit(50)
    return [notification_out(row) for row in db.scalars(stmt)]


def notifications_after(db: Session, user_id: str, after_id: int) -> list[NotificationOut]:
    stmt = select(MemberNotification).where(
        MemberNotification.user_id == user_id, MemberNotification.id > after_id,
    ).order_by(MemberNotification.id).limit(50)
    return [notification_out(row) for row in db.scalars(stmt)]


def mark_read(db: Session, notification_id: int, user_id: str) -> NotificationOut:
    row = db.get(MemberNotification, notification_id)
    if row is None or row.user_id != user_id:
        raise ApiError(404, "NOT_FOUND", "Notification not found")
    if row.read_at is None:
        row.read_at = utcnow()
        db.commit()
    return notification_out(row)
