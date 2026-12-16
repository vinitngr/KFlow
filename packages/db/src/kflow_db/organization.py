from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, utcnow

# Default organization present in every deployment. Single-org today: there
# is no org create/switch API or UI yet, and all rows default to this org.
DEFAULT_ORG_ID = 1
DEFAULT_ORG_NAME = "Default Organization"


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(
        String(120), nullable=False, default=DEFAULT_ORG_NAME
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
