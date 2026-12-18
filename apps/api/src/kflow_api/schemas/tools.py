"""Shapes for the diagnostic tool ping (Kipps → KFlow).

The ping is both a connectivity check and the discovery record for the Kipps
wire contract: it echoes what the caller actually sent (with secrets redacted)
so we can verify Kipps' behaviour before modelling it.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ToolPingOrganization(BaseModel):
    """The workspace the API key belongs to — from the DB, never hardcoded."""

    id: int
    name: str


class ToolPingIdentity(BaseModel):
    """The conversation identity the call arrived with, and where it came from.

    `source` is `header` (the `X-Phone-Number` header), `query`/`body`
    (development-only conveniences) or `none`. The agent-prompt path does not
    reach `ping`; it is proven by the concrete tool arguments.
    """

    phone: str | None = None
    source: str


class ToolPingObserved(BaseModel):
    """What the caller actually sent on this request."""

    headers: dict[str, str]
    body: Any | None = None
    # Shown only when the body was not valid JSON.
    rawPreview: str | None = None


class ToolPingResponse(BaseModel):
    """Diagnostic response confirming API reachability and API key verification."""

    ok: bool
    authorized: bool
    keyName: str | None = None
    organization: ToolPingOrganization | None = None
    identity: ToolPingIdentity
    observed: ToolPingObserved
    service: str = "kflow-api"
    env: str
    echo: str
    source: str
    receivedAt: str
