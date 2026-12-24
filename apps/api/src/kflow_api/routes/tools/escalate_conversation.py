from fastapi import APIRouter, Depends, Request
from kflow_db import ApiKey
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import get_db, get_settings, require_tool_key, tool_phone_from_request
from kflow_api.schemas.escalations import EscalateInput, EscalateOutput
from kflow_api.services.escalations import escalate

router = APIRouter()


@router.post("/escalate_conversation", response_model=EscalateOutput, operation_id="escalate_conversation")
async def escalate_conversation(
    payload: EscalateInput,
    request: Request,
    key: ApiKey = Depends(require_tool_key),
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> EscalateOutput:
    try:
        return await escalate(db, config, payload, tool_phone_from_request(request), key)
    except Exception as error:
        from kflow_api.plugins.errors import ApiError

        if isinstance(error, ApiError):
            db.rollback()
            return EscalateOutput(ok=False, outcome="rejected", message=error.message)
        raise
