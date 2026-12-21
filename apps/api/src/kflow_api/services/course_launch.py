"""Send the approved course_launch template to selected demand learners."""

from __future__ import annotations

import logging
from datetime import date
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from kflow_db import Contact, Course, CourseLaunchDelivery, DemandEntry, utcnow
from kflow_kipps_client import KippsClient, KippsConfig, KippsError

from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.course_launch import (
    CourseLaunchOut,
    CourseLaunchRecipientOut,
    CourseLaunchStatusOut,
)

logger = logging.getLogger("kflow.course_launch")


def _eligible(db: Session, course: Course, ids: list[str]) -> list[tuple[DemandEntry, Contact]]:
    if not course.demand_id:
        raise ApiError(409, "NO_DEMAND", "This course is not linked to a demand topic")
    entries = list(db.scalars(select(DemandEntry).where(
        DemandEntry.topic_id == course.demand_id, DemandEntry.id.in_(ids)
    )))
    if len(entries) != len(set(ids)):
        raise ApiError(400, "INVALID_RECIPIENT", "A selected learner is not on this course's demand list")
    result = []
    for entry in entries:
        contact = db.get(Contact, entry.contact_id) if entry.contact_id else None
        if contact is None or not (entry.phone or contact.phone):
            raise ApiError(400, "INVALID_RECIPIENT", "Select verified learners with phone numbers")
        result.append((entry, contact))
    return result


def launch_status(db: Session, course: Course) -> CourseLaunchStatusOut:
    records = list(db.scalars(select(CourseLaunchDelivery).where(
        CourseLaunchDelivery.course_id == course.id
    )))
    return CourseLaunchStatusOut(recipients=[
        CourseLaunchRecipientOut(entryId=row.entry_id, status=row.status) for row in records
    ])


def send_launch(
    db: Session, course: Course, ids: list[str], early_bird_until: date,
    idempotency_key: str, config: Settings,
) -> CourseLaunchOut:
    if course.status != "Live":
        raise ApiError(409, "COURSE_NOT_LIVE", "Publish the course before notifying learners")
    if early_bird_until < utcnow().date():
        raise ApiError(400, "INVALID_DATE", "Early-bird pricing date must be today or later")
    if not all((
        config.kipps_api_token.strip(), config.kipps_agent_uuid.strip(),
        config.kipps_whatsapp_number.strip(),
    )):
        raise ApiError(503, "KIPPS_NOT_CONFIGURED", "Set Kipps API token, agent UUID and WhatsApp sender number on the API")
    image_url = f"{config.api_public_url.rstrip('/')}{course.banner_url or ''}"
    parsed = urlparse(image_url)
    if not course.banner_url or parsed.scheme != "https" or not parsed.netloc:
        raise ApiError(409, "BANNER_REQUIRED", "Upload a course banner and set a public HTTPS API URL before sending")
    recipients = _eligible(db, course, ids)
    client = KippsClient(KippsConfig(
        base_url=config.kipps_api_base_url,
        api_key=config.kipps_api_token,
        timeout_seconds=config.kipps_api_timeout_seconds,
        max_retries=0,
    ))
    results = []
    for entry, contact in recipients:
        previous = db.scalar(select(CourseLaunchDelivery).where(
            CourseLaunchDelivery.course_id == course.id,
            CourseLaunchDelivery.entry_id == entry.id,
        ))
        if previous:
            results.append(CourseLaunchRecipientOut(
                entryId=entry.id, status="alreadySent" if previous.status == "accepted" else "uncertain"
            ))
            continue
        # Commit the claim before calling Kipps. A timeout has unknown delivery
        # state, so a repeated click must not silently send a duplicate.
        claim = CourseLaunchDelivery(
            course_id=course.id, entry_id=entry.id,
            request_key=idempotency_key, status="sending",
        )
        db.add(claim)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            # A concurrent request claimed this learner first. It owns the send.
            results.append(CourseLaunchRecipientOut(entryId=entry.id, status="uncertain"))
            continue
        try:
            client.messages.send_course_launch(
                agent_uuid=config.kipps_agent_uuid,
                whatsapp_number=config.kipps_whatsapp_number,
                to=entry.phone or contact.phone,
                image_url=image_url,
                learner_name=contact.name.strip() if contact.name.strip() and contact.name != contact.phone else "there",
                requested_topic=entry.asked_topic or course.title,
                course_title=course.title,
                price=f"{course.price:,}",
                early_bird_until=early_bird_until.strftime("%d %b %Y"),
            )
        except KippsError as exc:
            claim.status = "uncertain"
            logger.warning("Course launch delivery uncertain", extra={
                "course_id": course.id, "entry_id": entry.id, "error_type": type(exc).__name__
            })
            results.append(CourseLaunchRecipientOut(entryId=entry.id, status="uncertain"))
        else:
            claim.status = "accepted"
            results.append(CourseLaunchRecipientOut(entryId=entry.id, status="accepted"))
        db.commit()
    return CourseLaunchOut(
        idempotencyKey=idempotency_key,
        recipients=results,
        accepted=sum(row.status == "accepted" for row in results),
        alreadySent=sum(row.status == "alreadySent" for row in results),
        uncertain=sum(row.status == "uncertain" for row in results),
    )
