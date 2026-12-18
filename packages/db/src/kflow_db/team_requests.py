from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, utcnow
from .organization import DEFAULT_ORG_ID


class TeamRequest(Base):
    __tablename__ = "team_requests"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: f"REQ-{uuid4().hex[:16]}"
    )
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), default=DEFAULT_ORG_ID)
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True)
    request_hash: Mapped[str] = mapped_column(String(64))
    learner_name: Mapped[str | None] = mapped_column(String(160))
    phone: Mapped[str] = mapped_column(String(40), index=True)
    email: Mapped[str | None] = mapped_column(String(320))
    conversation_id: Mapped[str | None] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(40), default="other")
    request: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open", index=True)
    resolved_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    resolved_by_name: Mapped[str | None] = mapped_column(String(160))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
