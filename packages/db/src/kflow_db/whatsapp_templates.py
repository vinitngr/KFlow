from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, utcnow
from .organization import DEFAULT_ORG_ID


class WhatsAppTemplate(Base):
    """WhatsApp template metadata synced from Kipps/Meta for preview + sending."""

    __tablename__ = "whatsapp_templates"
    __table_args__ = (
        UniqueConstraint("org_id", "template_id", "language", name="uq_whatsapp_template_org_tpl_lang"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    template_id: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    language: Mapped[str] = mapped_column(String(40), nullable=False, default="en")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    components: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    raw: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    synced_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
