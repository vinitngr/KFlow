from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, LargeBinary, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    """Naive UTC timestamp; SQLite treats datetimes without timezone info."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False, default="Member")
    hue: Mapped[str | None] = mapped_column(String(16), nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    sessions: Mapped[list[AuthSession]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    password_tokens: Mapped[list[PasswordToken]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    user: Mapped[User] = relationship(back_populates="sessions")


class PasswordToken(Base):
    __tablename__ = "password_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    purpose: Mapped[str] = mapped_column(String(20), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    user: Mapped[User] = relationship(back_populates="password_tokens")


class WorkspaceSettings(Base):
    """Single-org workspace configuration. Exactly one row (id=1).

    Stable fields get real columns; evolving sections (escalation, refund
    policy, …) live in `extra` as a wire-shaped JSON document so new fields
    never need a migration while the product is still moving fast.
    """

    __tablename__ = "workspace_settings"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    workspace_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Kipps.ai")
    support_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    email_provider: Mapped[str] = mapped_column(String(40), nullable=False, default="console")
    email_from_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    email_from_address: Mapped[str | None] = mapped_column(String(320), nullable=True)

    logo_mime: Mapped[str | None] = mapped_column(String(80), nullable=True)
    logo_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    logo_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    extra: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    updated_by: Mapped[str | None] = mapped_column(String(36), nullable=True)


class ApiKey(Base):
    """Keys we issue so external systems can call KFlow's API.

    Like sessions, only the SHA-256 hash is stored — the raw token is shown
    exactly once at creation. `created_by` is intentionally not a foreign key:
    it is audit metadata that should survive user removal.
    """

    __tablename__ = "api_keys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    prefix: Mapped[str] = mapped_column(String(32), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class BootstrapState(Base):
    """The pending first-run claim, if the workspace has no Owner yet.

    The raw token is stored (not a hash) on purpose: the whole point is to
    reprint the same setup URL on every boot until someone claims it. The
    token is single-use, grants exactly one thing (creating the first Owner)
    and is deleted the moment it is used. Once an Owner exists this row is
    removed at boot and can never come back.
    """

    __tablename__ = "bootstrap_state"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    token: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class TeamProfile(Base):
    """Per-member ops profile, 1:1 with a user. Created on invite.

    `status` is the invite lifecycle: `pending` until the invitee sets a
    password, then `active` (or `disabled` by an admin). Assigned tags are a
    subset of the workspace tag vocabulary, cascaded when a tag is removed.
    Load/rating fields are real columns from day one but stay at their empty
    defaults until chats are real.
    """

    __tablename__ = "team_profiles"

    STATUS_ACTIVE = "active"
    STATUS_PENDING = "pending"
    STATUS_DISABLED = "disabled"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    # Personal presence: the member's own on/off switch for escalations.
    # Self-service only — admins set status (enable/disable), never this.
    available: Mapped[bool] = mapped_column(nullable=False, default=True)
    assigned_tags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    capacity: Mapped[int] = mapped_column(nullable=False, default=6)
    rating: Mapped[float] = mapped_column(nullable=False, default=0.0)
    avg_pickup_seconds: Mapped[int | None] = mapped_column(nullable=True)
    handled_total: Mapped[int] = mapped_column(nullable=False, default=0)
    handled_by_tag: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    invited_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    invited_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship()
