from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.errors import ApiError
from kflow_api.services.auth import AuthenticatedUser


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[Session]:
    db = request.app.state.session_factory()
    try:
        yield db
    finally:
        db.close()


def require_admin(
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Shared admin gate for admin routes that mutate workspace state."""
    if user.role.lower() != "admin":
        raise ApiError(403, "FORBIDDEN", "Only an admin can do this")
    return user
