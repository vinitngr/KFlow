"""Kipps learner context lookup."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kflow_api.plugins.dependencies import get_db, require_tool_key, tool_phone_from_request
from kflow_api.schemas.tool_learner_context import ToolLearnerContextRequest, ToolLearnerContextResponse
from kflow_api.services.tool_learner_context import get_learner_context as lookup

router = APIRouter()


@router.post(
    "/get_learner_context",
    response_model=ToolLearnerContextResponse,
    response_model_exclude_none=True,
    operation_id="get_learner_context",
    dependencies=[Depends(require_tool_key)],
)
def get_learner_context(
    payload: ToolLearnerContextRequest,
    phone: str | None = Depends(tool_phone_from_request),
    db: Session = Depends(get_db),
) -> ToolLearnerContextResponse:
    return lookup(db, payload, phone)
