from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import (
    get_db, get_settings, require_tool_key, tool_phone_from_request,
)
from kflow_api.schemas.tool_demo import ToolDemoRequest, ToolDemoResponse
from kflow_api.services.tool_demo import request_demo as register_demo

router = APIRouter()


@router.post("/request_demo", response_model=ToolDemoResponse,
             operation_id="request_demo", dependencies=[Depends(require_tool_key)])
def request_demo(payload: ToolDemoRequest,
                 phone: str | None = Depends(tool_phone_from_request),
                 db: Session = Depends(get_db),
                 settings: Settings = Depends(get_settings)) -> ToolDemoResponse:
    return register_demo(db, settings, payload, phone)
