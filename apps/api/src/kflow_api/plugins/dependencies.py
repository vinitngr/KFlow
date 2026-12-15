from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, Request
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from kflow_db import ApiKey
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.errors import ApiError
from kflow_api.services.api_keys import resolve_api_key
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.team import ROLE_ADMIN, ROLE_OWNER, normalize_role

_bearer_scheme = HTTPBearer(auto_error=False)
_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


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
    """Shared admin gate for admin routes that mutate workspace state.

    Rank-based: owner and admin pass; manager and member are read-only."""
    if normalize_role(user.role) not in (ROLE_OWNER, ROLE_ADMIN):
        raise ApiError(403, "FORBIDDEN", "Only an admin can do this")
    return user


def require_tool_key(
    bearer: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    header_key: str | None = Depends(_api_key_header),
    db: Session = Depends(get_db),
) -> ApiKey:
    """Verify inbound Kipps / OpenAPI tool calls using a workspace API key."""
    raw = bearer.credentials if bearer and bearer.credentials else header_key
    key = resolve_api_key(db, raw)
    if key is None:
        raise ApiError(401, "UNAUTHORIZED", "A valid KFlow API key is required")
    return key
