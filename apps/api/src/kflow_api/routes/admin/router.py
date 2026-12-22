from fastapi import APIRouter

from kflow_api.routes.admin import (
    activity,
    api_keys,
    branding,
    broadcast,
    contacts,
    course_batches,
    course_content,
    course_demo,
    course_learners,
    courses,
    demand,
    email,
    enrollments,
    escalations,
    health,
    refunds,
    settings,
    tags,
    team_requests,
    team,
)

router = APIRouter()
router.include_router(activity.router)
router.include_router(branding.router)
router.include_router(api_keys.router)
router.include_router(settings.router)
router.include_router(email.router)
router.include_router(team.router)
router.include_router(escalations.router)
router.include_router(courses.router)
router.include_router(course_batches.router)
router.include_router(course_learners.router)
router.include_router(course_content.router)
router.include_router(course_demo.router)
router.include_router(contacts.router)
router.include_router(tags.router)
router.include_router(enrollments.router)
router.include_router(demand.router)
router.include_router(health.router)
router.include_router(refunds.router)
router.include_router(team_requests.router)
router.include_router(broadcast.router)
