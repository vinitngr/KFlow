from fastapi import APIRouter, Depends, Request
from kflow_db import ApiKey
from sqlalchemy.orm import Session

from kflow_api.plugins.dependencies import (
    get_db,
    require_tool_key,
    tool_phone_from_request,
)
from kflow_api.schemas.team_requests import ToolTeamRequest, ToolTeamRequestResult
from kflow_api.services.team_requests import record_team_request

router = APIRouter(tags=["tools"])


@router.post(
    "/team_help",
    response_model=ToolTeamRequestResult,
    operation_id="request_team_help",
    summary="Log a learner request for the team to follow up",
)
def request_team_help(
    payload: ToolTeamRequest,
    request: Request,
    key: ApiKey = Depends(require_tool_key),
    db: Session = Depends(get_db),
) -> ToolTeamRequestResult:
    try:
        return record_team_request(db, payload, tool_phone_from_request(request))
    except Exception as error:
        from kflow_api.plugins.errors import ApiError

        if isinstance(error, ApiError):
            db.rollback()
            return ToolTeamRequestResult(outcome="rejected", message=error.message)
        raise
