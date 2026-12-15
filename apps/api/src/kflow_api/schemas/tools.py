from __future__ import annotations

from pydantic import BaseModel, Field


class ToolPingRequest(BaseModel):
    """Optional diagnostic payload sent by an agent when testing tool connectivity."""

    message: str = Field(default="ping", description="Optional message to echo back.")
    source: str = Field(default="kipps", description="Caller identifier for debugging.")


class ToolPingResponse(BaseModel):
    """Diagnostic response confirming API reachability and API key verification."""

    ok: bool
    authorized: bool
    keyName: str | None = None
    service: str = "kflow-api"
    env: str
    echo: str
    source: str
    receivedAt: str
