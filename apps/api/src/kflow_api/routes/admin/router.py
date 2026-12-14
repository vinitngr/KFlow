from fastapi import APIRouter

from kflow_api.routes.admin import health, users

router = APIRouter()
router.include_router(health.router)
router.include_router(users.router)
