from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, utcnow
from .organization import DEFAULT_ORG_ID


class ActivityEvent(Base):
    """Append-only internal activity / audit feed entry.

    One row is one business action (or a compressed run of the same action).
    Actor fields are denormalized snapshots on purpose: removing a team member
    must not erase who changed what, and a system/Kipps actor has no user row.
    `meta` is an open JSON bag shaped per event type in `docs/activity.md`.
    `count` + `last_at` support coalescing repeated edits instead of inserting a
    noisy row per field change.
    """

    __tablename__ = "activity_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )

    type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="info")
    summary: Mapped[str] = mapped_column(Text, nullable=False)

    # `team` is an internal KFlow teammate; `kipps` is the agent; `system` is a
    # webhook/job; `learner` is a contact acting for themselves.
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False, default="system")
    actor_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    actor_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    actor_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    actor_role: Mapped[str | None] = mapped_column(String(40), nullable=True)
    actor_hue: Mapped[str | None] = mapped_column(String(16), nullable=True)

    subject_type: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    subject_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    subject_label: Mapped[str | None] = mapped_column(String(200), nullable=True)

    meta: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    coalesce_key: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, index=True)
    last_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, index=True)
