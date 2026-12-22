"""Batch lookup and gated class-access tool (`get_batch`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import (
    get_db,
    get_settings,
    require_tool_key,
    tool_phone_from_request,
)
from kflow_api.schemas.tool_batches import ToolBatchRequest, ToolBatchResponse
from kflow_api.services.tool_batches import get_batch as lookup_batch

router = APIRouter()


@router.post(
    "/batch",
    response_model=ToolBatchResponse,
    operation_id="get_batch",
    dependencies=[Depends(require_tool_key)],
)
def get_batch(
    payload: ToolBatchRequest,
    header_phone: str | None = Depends(tool_phone_from_request),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ToolBatchResponse:
    return lookup_batch(db, settings, payload, header_phone)
