"""Diagnostic tool ping (Kipps → KFlow).

Two jobs:
1. Confirm Kipps can reach us and that its API key verifies — and report the
   organization the key belongs to, resolved from the DB via the key's
   `org_id` (never a hardcoded org, so per-org keys keep working later).
2. Record what the caller actually sent — identity, headers, body. This is
   the discovery probe for the Kipps wire contract: whatever shows up here
   gets verified in `docs/kipps/discovery-log.md` before it is modelled.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from kflow_db import utcnow

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import get_db, get_settings
from kflow_api.plugins.tool_identity import ToolIdentity, redacted_headers, tool_identity_of
from kflow_api.schemas.tools import (
    ToolPingIdentity,
    ToolPingObserved,
    ToolPingOrganization,
    ToolPingResponse,
)
from kflow_api.services.api_keys import organization_for_key, resolve_api_key

router = APIRouter()

_bearer = HTTPBearer(auto_error=False)
_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

# Cap the echo so a chatty caller cannot blow up the response.
MAX_RAW_PREVIEW = 2048
MAX_BODY_JSON = 4000


def _clip_body(parsed: Any) -> Any:
    text = json.dumps(parsed, default=str)
    if len(text) <= MAX_BODY_JSON:
        return parsed
    return text[:MAX_BODY_JSON] + "…(truncated)"


@router.post(
    "/ping",
    response_model=ToolPingResponse,
    operation_id="tool_ping",
    summary="Diagnostic tool ping",
    description=(
        "Verifies the API key, reports the organization it belongs to, and echoes "
        "what the caller sent (redacted headers, conversation identity, body). "
        "Use it to verify connectivity and to discover what Kipps includes on tool calls."
    ),
)
async def tool_ping(
    request: Request,
    bearer: HTTPAuthorizationCredentials | None = Depends(_bearer),
    header_key: str | None = Depends(_api_key_header),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ToolPingResponse:
    raw = bearer.credentials if bearer and bearer.credentials else header_key
    key = resolve_api_key(db, raw)

    raw_body = await request.body()
    parsed: Any = None
    preview: str | None = None
    if raw_body:
        try:
            parsed = json.loads(raw_body)
        except ValueError:
            preview = raw_body[:MAX_RAW_PREVIEW].decode("utf-8", errors="replace")
    body_obj = parsed if isinstance(parsed, dict) else {}

    identity = tool_identity_of(request)
    if identity.phone is None and not settings.is_production:
        body_phone = str(body_obj.get("phone") or "").strip()
        if body_phone:
            identity = ToolIdentity(phone=body_phone, source="body")

    org = organization_for_key(db, key) if key is not None else None

    # Re-enable when debugging the Kipps wire contract (2026-12-16 finding:
    # Kipps sends no learner-phone header; see kipps-config/ping-tool.md):
    # logger.info(
    #     "TOOL PING\n"
    #     "  authorized: %s | key: %s | org: %s\n"
    #     "  identity:   phone=%s source=%s\n"
    #     "  headers:    %s\n"
    #     "  body:       %s",
    #     key is not None,
    #     key.name if key else None,
    #     org.name if org else None,
    #     identity.phone,
    #     identity.source,
    #     json.dumps(redacted_headers(request.headers), indent=2),
    #     json.dumps(body_out, indent=2) if body_out is not None else "(empty)",
    # )
    body_out = _clip_body(parsed) if parsed is not None else None

    return ToolPingResponse(
        ok=True,
        authorized=key is not None,
        keyName=key.name if key is not None else None,
        organization=ToolPingOrganization(id=org.id, name=org.name) if org else None,
        identity=ToolPingIdentity(phone=identity.phone, source=identity.source),
        observed=ToolPingObserved(
            headers=redacted_headers(request.headers),
            body=body_out,
            rawPreview=preview,
        ),
        env=settings.env,
        echo=str(body_obj.get("message") or "ping"),
        source=str(body_obj.get("source") or "kipps"),
        receivedAt=utcnow().isoformat(),
    )
