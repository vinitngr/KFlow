from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, Request
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from kflow_db import ApiKey
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.auth import get_current_user
from kflow_api.plugins.errors import ApiError
from kflow_api.plugins.tool_identity import tool_identity_of
from kflow_api.services.api_keys import resolve_api_key
from kflow_api.services.activity import actor_from_api_key
from kflow_api.services.auth import AuthenticatedUser
from kflow_api.services.settings import get_workspace_settings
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
    request: Request,
    bearer: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    header_key: str | None = Depends(_api_key_header),
    db: Session = Depends(get_db),
) -> ApiKey:
    """Verify inbound Kipps / OpenAPI tool calls using a workspace API key."""
    raw = bearer.credentials if bearer and bearer.credentials else header_key
    key = resolve_api_key(db, raw)
    if key is None:
        raise ApiError(401, "UNAUTHORIZED", "A valid KFlow API key is required")
    request.state.tool_authenticated = True
    request.state.tool_actor = actor_from_api_key(key)
    return key


def tool_phone_from_request(request: Request) -> str | None:
    """The conversation identity for this tool call, resolved once per request
    by `ToolIdentityMiddleware` into `request.state` (header, or a development
    `?phone=` query override)."""
    return tool_identity_of(request).phone


def get_payment_gateway(request: Request, db: Session = Depends(get_db)):
    """The configured payment gateway for this workspace.

    Credentials live in the workspace settings row (Settings → Payments), not
    env, because the gateway account belongs to the organisation. Built per
    request so a settings change takes effect without a restart and tests can
    inject a fake transport via `app.state.payment_transport`.
    """
    from kflow_payments import PaymentConfigError

    from kflow_api.services.payments import gateway_for_workspace
    from kflow_api.services.settings import payment_gateway_of

    settings: Settings = get_settings(request)
    ws = get_workspace_settings(db, settings)
    gateway = payment_gateway_of(ws)
    try:
        return gateway_for_workspace(
            db,
            provider=str(gateway.get("provider") or "none"),
            key_id=str(gateway.get("razorpayKeyId") or ""),
            key_secret=str(gateway.get("razorpayKeySecret") or ""),
            webhook_secret=str(gateway.get("razorpayWebhookSecret") or ""),
            transport=getattr(request.app.state, "payment_transport", None),
        )
    except PaymentConfigError as exc:
        raise ApiError(503, "CONFIG_ERROR", str(exc)) from exc
