"""Kipps demand capture tool (`join_waitlist`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from kflow_db import ApiKey
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import (
    get_db,
    get_settings,
    require_tool_key,
    tool_phone_from_request,
)
from kflow_api.schemas.demand import ToolDemandRequest, ToolDemandResponse
from kflow_api.services import demand as demand_service

router = APIRouter(tags=["tools"])


@router.post(
    "/waitlist",
    response_model=ToolDemandResponse,
    operation_id="tool_join_waitlist",
    summary="Record unmet-course demand / join a waitlist",
    description=(
        "Call only after course lookup finds no matching live course. Merges "
        "into an existing demand topic when the keyword matches, upserts the "
        "learner by phone, and never duplicates the same user for the same topic."
    ),
)
def join_waitlist(
    payload: ToolDemandRequest,
    request: Request,
    key: ApiKey = Depends(require_tool_key),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> ToolDemandResponse:
    return demand_service.record_demand(
        db,
        payload,
        conversation_phone=tool_phone_from_request(request),
        config=config,
    )
