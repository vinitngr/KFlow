"""Live workload: open escalations per member.

One definition of "open load", shared by routing and the team list, so the
number an admin sees on `/admin/team` and the number the router uses can never
drift. A picked-up chat still occupies the member until it is resolved, so both
open states count.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from kflow_db import DEFAULT_ORG_ID, Escalation

OPEN_STATUSES = ("assigned", "picked_up")


def open_load_by_user(db: Session) -> dict[str, int]:
    rows = db.execute(
        select(Escalation.assigned_user_id, func.count())
        .where(
            Escalation.org_id == DEFAULT_ORG_ID,
            Escalation.assigned_user_id.is_not(None),
            Escalation.status.in_(OPEN_STATUSES),
        )
        .group_by(Escalation.assigned_user_id)
    ).all()
    return {user_id: count for user_id, count in rows}
