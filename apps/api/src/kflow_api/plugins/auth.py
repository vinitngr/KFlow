from __future__ import annotations

from fastapi import Request
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from kflow_api.plugins.errors import ApiError, error_json_response
from kflow_api.services.auth import AuthenticatedUser, resolve_session


class AdminAuthMiddleware(BaseHTTPMiddleware):
    """Fast pre-check for dashboard/admin routes.

    The per-route dependency still validates, so a route can never rely on the
    middleware alone. The middleware exists so protected prefixes fail closed
    even if a new route forgets the dependency.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method == "OPTIONS" or not request.url.path.startswith("/api/admin"):
            return await call_next(request)

        settings = request.app.state.settings
        user = await run_in_threadpool(
            resolve_session,
            request.app.state.session_factory,
            request.cookies.get(settings.session_cookie_name),
        )
        if user is None:
            return error_json_response(
                request,
                status_code=401,
                code="UNAUTHORIZED",
                message="A valid KFlow session is required",
            )
        request.state.auth_user = user
        return await call_next(request)


def get_current_user(request: Request) -> AuthenticatedUser:
    cached = getattr(request.state, "auth_user", None)
    if isinstance(cached, AuthenticatedUser):
        return cached

    settings = request.app.state.settings
    user = resolve_session(
        request.app.state.session_factory,
        request.cookies.get(settings.session_cookie_name),
    )
    if user is None:
        raise ApiError(401, "UNAUTHORIZED", "A valid KFlow session is required")
    request.state.auth_user = user
    return user
