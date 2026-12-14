from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from kflow_db import AuthSession, PasswordToken, User, utcnow
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

PASSWORD_HASHER = PasswordHasher()


@dataclass(frozen=True)
class AuthenticatedUser:
    id: str
    email: str
    name: str
    role: str
    hue: str | None


def normalize_email(email: str) -> str:
    return email.strip().lower()


def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == normalize_email(email)))


def get_user_by_id(db: Session, user_id: str) -> User | None:
    return db.get(User, user_id)


def create_user(
    db: Session,
    *,
    email: str,
    name: str,
    role: str = "Member",
    hue: str | None = None,
    password: str | None = None,
) -> User:
    user = User(
        email=normalize_email(email),
        name=name.strip() or normalize_email(email).split("@", 1)[0],
        role=role.strip() or "Member",
        hue=hue,
        password_hash=hash_password(password) if password else None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = get_user_by_email(db, email)
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        return None
    return user


def create_session(
    db: Session,
    user: User,
    *,
    ttl_hours: int,
) -> str:
    raw_token = secrets.token_urlsafe(48)
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=utcnow() + timedelta(hours=ttl_hours),
        )
    )
    db.commit()
    return raw_token


def resolve_session(
    session_factory: sessionmaker[Session],
    raw_token: str | None,
) -> AuthenticatedUser | None:
    if not raw_token:
        return None
    with session_factory() as db:
        auth_session = db.scalar(
            select(AuthSession).where(AuthSession.token_hash == hash_token(raw_token))
        )
        if not auth_session:
            return None
        if auth_session.revoked_at is not None or auth_session.expires_at <= utcnow():
            return None
        user = auth_session.user
        if not user.is_active:
            return None
        return AuthenticatedUser(
            id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            hue=user.hue,
        )


def revoke_session(db: Session, raw_token: str | None) -> None:
    if not raw_token:
        return
    db.execute(
        update(AuthSession)
        .where(AuthSession.token_hash == hash_token(raw_token), AuthSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    db.commit()


def revoke_user_sessions(db: Session, user_id: str) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    db.commit()


def create_password_token(
    db: Session,
    user: User,
    *,
    purpose: str,
    ttl_minutes: int,
) -> str:
    now = utcnow()
    db.execute(
        update(PasswordToken)
        .where(
            PasswordToken.user_id == user.id,
            PasswordToken.purpose == purpose,
            PasswordToken.used_at.is_(None),
        )
        .values(used_at=now)
    )
    raw_token = secrets.token_urlsafe(32)
    db.add(
        PasswordToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            purpose=purpose,
            expires_at=now + timedelta(minutes=ttl_minutes),
        )
    )
    db.commit()
    return raw_token


def consume_password_token(
    db: Session,
    raw_token: str,
    *,
    purpose: str,
) -> User | None:
    token = db.scalar(
        select(PasswordToken).where(
            PasswordToken.token_hash == hash_token(raw_token),
            PasswordToken.purpose == purpose,
            PasswordToken.used_at.is_(None),
        )
    )
    if not token or token.expires_at <= utcnow():
        return None
    token.used_at = utcnow()
    db.commit()
    return token.user


def set_password(db: Session, user: User, password: str) -> None:
    user.password_hash = hash_password(password)
    db.commit()
