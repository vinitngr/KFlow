from __future__ import annotations

from fastapi import APIRouter

from kflow_api.routes.tools.courses import router as courses_router
from kflow_api.routes.tools.batches import router as batches_router
from kflow_api.routes.tools.demand import router as demand_router
from kflow_api.routes.tools.payments import router as payments_router
from kflow_api.routes.tools.ping import router as ping_router
from kflow_api.routes.tools.create_refund_request import router as refund_create_router
from kflow_api.routes.tools.get_refund_status import router as refund_status_router
from kflow_api.routes.tools.team_requests import router as team_requests_router
from kflow_api.routes.tools.request_demo import router as demo_router
from kflow_api.routes.tools.get_learner_context import router as learner_context_router
from kflow_api.routes.tools.escalate_conversation import router as escalation_router
from kflow_api.routes.tools.internal_issues import router as internal_issues_router

router = APIRouter()
router.include_router(ping_router)
router.include_router(courses_router)
router.include_router(batches_router)
router.include_router(payments_router)
router.include_router(demand_router)
router.include_router(refund_create_router)
router.include_router(refund_status_router)
router.include_router(team_requests_router)
router.include_router(demo_router)
router.include_router(learner_context_router)
router.include_router(escalation_router)
router.include_router(internal_issues_router)
