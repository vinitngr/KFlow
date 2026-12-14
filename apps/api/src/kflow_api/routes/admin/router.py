from fastapi import APIRouter

from kflow_api.routes.admin import api_keys, branding, email, health, settings, users

router = APIRouter()
router.include_router(branding.router)
router.include_router(api_keys.router)
router.include_router(settings.router)
router.include_router(email.router)
router.include_router(users.router)
router.include_router(health.router)
