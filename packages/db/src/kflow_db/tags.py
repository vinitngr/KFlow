from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, utcnow
from .organization import DEFAULT_ORG_ID


class Tag(Base):
    """A workspace tag definition.

    KFlow is the source of truth; `slug` is the stable key and also the tag
    name mirrored to Kipps. `kipps_tag_id` remembers the remote UUID once the
    tag has been created or matched in Kipps.
    """

    __tablename__ = "tags"
    __table_args__ = (UniqueConstraint("org_id", "slug", name="uq_tag_org_slug"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(200), nullable=False)
    type: Mapped[str] = mapped_column(String(30), nullable=False, default="manual")
    kipps_tag_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class ContactTag(Base):
    """One tag assignment on a contact, attributed to its source record.

    `source_type` + `source_id` is polymorphic and intentionally has no DB
    foreign key: removing a tag must never delete the source business record.
    """

    __tablename__ = "contact_tags"
    __table_args__ = (
        UniqueConstraint(
            "contact_id", "tag_id", "source_type", "source_id",
            name="uq_contact_tag_source",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    contact_id: Mapped[str] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tag_id: Mapped[str] = mapped_column(
        ForeignKey("tags.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_type: Mapped[str] = mapped_column(String(30), nullable=False, default="manual")
    source_id: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    contact: Mapped["Contact"] = relationship("Contact", back_populates="tag_assignments")
    tag: Mapped[Tag] = relationship("Tag")


if TYPE_CHECKING:
    from .courses import Contact
