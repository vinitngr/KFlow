from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from kflow_db import utcnow
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import get_db, get_settings
from kflow_api.schemas.tools import ToolPingRequest, ToolPingResponse
from kflow_api.services.api_keys import resolve_api_key

router = APIRouter()

_bearer = HTTPBearer(auto_error=False)
_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


@router.post(
    "/ping",
    response_model=ToolPingResponse,
    operation_id="tool_ping",
    summary="Diagnostic tool ping",
    description="Verifies Authorization / X-API-Key header and returns API health + echo data for agent debugging.",
)
def tool_ping(
    payload: ToolPingRequest | None = None,
    bearer: HTTPAuthorizationCredentials | None = Depends(_bearer),
    header_key: str | None = Depends(_api_key_header),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ToolPingResponse:
    raw = bearer.credentials if bearer and bearer.credentials else header_key
    key = resolve_api_key(db, raw)
    body = payload or ToolPingRequest()
    return ToolPingResponse(
        ok=True,
        authorized=key is not None,
        keyName=key.name if key is not None else None,
        env=settings.env,
        echo=body.message,
        source=body.source,
        receivedAt=utcnow().isoformat(),
    )
