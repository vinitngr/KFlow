from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from kflow_db import ApiKey
from kflow_api.config import Settings
from kflow_api.plugins.dependencies import get_db, get_settings, require_tool_key, tool_phone_from_request
from kflow_api.schemas.refunds import RefundCreate, RefundToolResult
from kflow_api.services.refund_tools import create_tool_refund

router = APIRouter()


@router.post("/create_refund_request", response_model=RefundToolResult, operation_id="create_refund_request")
def create_refund_request(payload: RefundCreate, request: Request, key: ApiKey = Depends(require_tool_key),
                          db: Session = Depends(get_db), config: Settings = Depends(get_settings)) -> RefundToolResult:
    return create_tool_refund(db, config, payload, tool_phone_from_request(request))
