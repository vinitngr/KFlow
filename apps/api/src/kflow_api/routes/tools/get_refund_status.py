from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from kflow_db import ApiKey
from kflow_api.plugins.dependencies import get_db, require_tool_key, tool_phone_from_request
from kflow_api.schemas.refunds import RefundStatusRequest, RefundToolResult
from kflow_api.services.refund_tools import tool_refund_status

router = APIRouter()


@router.post("/refund_status", response_model=RefundToolResult, operation_id="get_refund_status")
def get_refund_status(payload: RefundStatusRequest, request: Request, key: ApiKey = Depends(require_tool_key),
                      db: Session = Depends(get_db)) -> RefundToolResult:
    return tool_refund_status(db, payload, tool_phone_from_request(request))
