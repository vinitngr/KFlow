"""Identity interception for Kipps tool calls.

The WhatsApp phone number is the conversation identity for `/api/tools/*`.
Kipps injects it into the agent prompt (`phone_number`); the agent passes it
explicitly as the `phone` tool argument. Kipps does not interpolate API
Function headers or tool arguments. KFlow still honours an `X-Phone-Number`
header when present (future-proofing and local tooling) and rejects a
header/argument mismatch.

This middleware resolves the header/query identity once per request and stashes
it in `request.state`, so every tool route reads the same value instead of
re-declaring the header — and the diagnostic ping can show exactly what
arrived. Tool services resolve the `phone` argument against that identity.

Development convenience: outside Kipps (curl, scripts) the number can also be
passed as a `?phone=` query parameter. Production ignores the query param so
a URL can never override the channel identity.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

TOOL_PHONE_HEADER = "X-Phone-Number"
TOOL_PATH_PREFIX = "/api/tools"

# Never echoed back, even by the diagnostic ping.
SENSITIVE_HEADERS = frozenset({
    "authorization",
    "x-api-key",
    "proxy-authorization",
    "cookie",
    "x-webhook-signature",
})


@dataclass(frozen=True)
class ToolIdentity:
    phone: str | None
    source: str  # "header" | "query" (development only) | "body" (development only) | "none"


def redacted_headers(headers: Mapping[str, str]) -> dict[str, str]:
    """Copy of the inbound headers safe to echo: secret-bearing names are
    replaced, everything else is truncated so a chatty caller cannot blow up
    the response."""
    return {
        name: "[redacted]" if name.lower() in SENSITIVE_HEADERS else value[:512]
        for name, value in headers.items()
    }


def is_unresolved_placeholder(value: str | None) -> bool:
    """Kipps API Function headers do not interpolate `{{...}}` variables; a
    literal placeholder can arrive when one is configured. Treat it as absent
    instead of as a phone number."""
    text = (value or "").strip()
    return text.startswith("{{") and text.endswith("}}")


def tool_identity_of(request: Request) -> ToolIdentity:
    """The identity for this request — middleware-stashed when present,
    otherwise derived straight from the header (defensive fallback for test
    apps that skip the middleware)."""
    identity = getattr(request.state, "tool_identity", None)
    if identity is not None:
        return identity
    phone = request.headers.get(TOOL_PHONE_HEADER, "").strip() or None
    if is_unresolved_placeholder(phone):
        phone = None
    return ToolIdentity(phone=phone, source="header" if phone else "none")


class ToolIdentityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path.startswith(TOOL_PATH_PREFIX):
            settings = getattr(request.app.state, "settings", None)
            dev = not getattr(settings, "is_production", True)
            phone = request.headers.get(TOOL_PHONE_HEADER, "").strip() or None
            if is_unresolved_placeholder(phone):
                phone = None
            source = "header" if phone else "none"
            if phone is None and dev:
                from_query = request.query_params.get("phone", "").strip()
                if from_query:
                    # A raw "+" in a query string arrives as a space; in a
                    # phone it always means "+".
                    phone, source = from_query.replace(" ", "+"), "query"
            request.state.tool_identity = ToolIdentity(phone=phone, source=source)
        return await call_next(request)
