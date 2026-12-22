"""Manual broadcast/template sends through Kipps (admin-triggered)."""

from __future__ import annotations

import logging
import re

from kflow_db import Contact, ContactTag, Tag
from kflow_kipps_client import KippsClient, KippsConfig, KippsError
from kflow_kipps_client.messages import _BODY_TEMPLATES
from sqlalchemy import select
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.schemas.broadcast import (
    BroadcastSendIn,
    BroadcastSendOut,
    BroadcastSendResultOut,
    BroadcastTemplateFieldOut,
    BroadcastTemplateOut,
    BroadcastTemplatesOut,
)

logger = logging.getLogger("kflow.broadcast")

VAR_RE = re.compile(r"{{\s*([a-zA-Z0-9_]+)\s*}}")

VARIABLES = [
    {"key": "name", "label": "Full name", "example": "Asha Sharma"},
    {"key": "first_name", "label": "First name", "example": "Asha"},
    {"key": "last_name", "label": "Last name", "example": "Sharma"},
    {"key": "phone", "label": "Phone number", "example": "+9198..."},
    {"key": "email", "label": "Email", "example": "asha@example.com"},
]


def _body_fields(count: int, labels: list[tuple[str, str]] | None = None) -> list[BroadcastTemplateFieldOut]:
    labels = labels or []
    fields: list[BroadcastTemplateFieldOut] = []
    for i in range(count):
        if i < len(labels):
            key, label = labels[i]
            placeholder = label
        else:
            key, label, placeholder = f"body_{i+1}", f"Body parameter {i+1}", f"Value for {{{{{i+1}}}}}"
        fields.append(BroadcastTemplateFieldOut(key=key, label=label, placeholder=placeholder))
    return fields


_CATALOG: list[BroadcastTemplateOut] = [
    BroadcastTemplateOut(name="course_launch", label="Course launch", description="Image-header launch announcement.", kind="course_launch", headerImage=True, fields=[
        BroadcastTemplateFieldOut(key="image_url", label="Header image URL", placeholder="https://..."),
        BroadcastTemplateFieldOut(key="requested_topic", label="Requested topic / interest", placeholder="Data Analytics"),
        BroadcastTemplateFieldOut(key="course_title", label="Course title", placeholder="Data Analytics Bootcamp"),
        BroadcastTemplateFieldOut(key="price", label="Price", placeholder="4,999"),
        BroadcastTemplateFieldOut(key="early_bird_until", label="Early-bird until", placeholder="31 Dec 2026"),
    ]),
]

_BODY_LABELS: dict[str, list[tuple[str, str]]] = {
    "paymentReceived": [("learner_name", "Learner name"), ("amount", "Amount"), ("course_title", "Course title"), ("order_id", "Order ID")],
    "paymentFailed": [("learner_name", "Learner name"), ("amount", "Amount"), ("course_title", "Course title"), ("order_id", "Order ID"), ("payment_url", "Payment URL")],
    "paymentLinkExpired": [("learner_name", "Learner name"), ("course_title", "Course title"), ("order_id", "Order ID"), ("payment_url", "Payment URL"), ("amount", "Amount")],
    "paymentReminder": [("learner_name", "Learner name"), ("amount", "Amount"), ("course_title", "Course title"), ("order_id", "Order ID"), ("payment_url", "Payment URL")],
    "demoReminder": [("learner_name", "Learner name"), ("course_title", "Course title"), ("date_time", "Date & time"), ("meet_url", "Meet URL")],
    "classStartingSoon": [("learner_name", "Learner name"), ("course_title", "Course title"), ("date_time", "Date & time"), ("meet_url", "Meet URL")],
    "refundReceived": [("learner_name", "Learner name"), ("request_id", "Request ID"), ("course_title", "Course title")],
    "refundApproved": [("learner_name", "Learner name"), ("request_id", "Request ID"), ("course_title", "Course title"), ("amount", "Amount")],
    "refundRejected": [("learner_name", "Learner name"), ("request_id", "Request ID"), ("course_title", "Course title"), ("note", "Note")],
    "refundNeedsInfo": [("learner_name", "Learner name"), ("request_id", "Request ID"), ("course_title", "Course title"), ("note", "Note")],
    "batchLinkUpdated": [("learner_name", "Learner name"), ("course_title", "Course title"), ("batch_name", "Batch name"), ("meet_url", "Meet URL")],
    "batchChanged": [("learner_name", "Learner name"), ("course_title", "Course title"), ("batch_name", "Batch name"), ("schedule", "Schedule")],
    "batchSwitchConfirmed": [("learner_name", "Learner name"), ("course_title", "Course title"), ("schedule", "Schedule"), ("meet_url", "Meet URL")],
    "waitlistJoined": [("learner_name", "Learner name"), ("course_title", "Course title"), ("detail", "Detail")],
    "programUpdate": [("learner_name", "Learner name"), ("course_title", "Course title"), ("detail", "Detail")],
    "postDemoOffer": [("learner_name", "Learner name"), ("course_title", "Course title"), ("price", "Price"), ("detail", "Detail")],
}

for _event, (_tpl_name, _count) in _BODY_TEMPLATES.items():
    labels = _BODY_LABELS.get(_event)
    _CATALOG.append(BroadcastTemplateOut(
        name=_tpl_name, label=_event,
        description=f"Body template ({_count} params).",
        kind="body", headerImage=False, fields=_body_fields(_count, labels),
    ))


def list_templates() -> BroadcastTemplatesOut:
    return BroadcastTemplatesOut(templates=_CATALOG, variables=VARIABLES)


def _split_name(name: str) -> tuple[str, str]:
    parts = [p for p in (name or "").strip().split() if p]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def _render(value: str, *, name: str, phone: str, email: str = "") -> str:
    first, last = _split_name(name)
    mapping = {
        "name": name or phone or "there",
        "first_name": first or name or "there",
        "last_name": last,
        "phone": phone,
        "email": email,
    }
    def repl(match: re.Match[str]) -> str:
        key = match.group(1)
        return mapping.get(key, match.group(0))
    return VAR_RE.sub(repl, value or "")


def _client(config: Settings) -> KippsClient:
    missing = []
    if not config.kipps_api_token.strip():
        missing.append("KIPPS_API_TOKEN (or KIPPS)")
    if not config.kipps_agent_uuid.strip():
        missing.append("KIPPS_AGENT_UUID")
    if not config.kipps_whatsapp_number.strip():
        missing.append("KIPPS_WHATSAPP_NUMBER")
    if missing:
        raise ApiError(503, "KIPPS_NOT_CONFIGURED", f"Missing Kipps config: {', '.join(missing)}")
    return KippsClient(KippsConfig(
        base_url=config.kipps_api_base_url,
        api_key=config.kipps_api_token,
        timeout_seconds=config.kipps_api_timeout_seconds,
        max_retries=0,
    ))


def _resolve_audience(db: Session, payload: BroadcastSendIn) -> list[Contact]:
    tag_ids = [t for t in payload.audience.tagIds if t]
    if not tag_ids:
        raise ApiError(400, "NO_AUDIENCE", "Pick at least one tag")

    rows = db.execute(
        select(Contact, ContactTag.tag_id)
        .join(ContactTag, ContactTag.contact_id == Contact.id)
        .where(ContactTag.tag_id.in_(tag_ids))
    ).all()

    by_contact: dict[str, Contact] = {}
    tags_by_contact: dict[str, set[str]] = {}
    for contact, tag_id in rows:
        by_contact[contact.id] = contact
        tags_by_contact.setdefault(contact.id, set()).add(tag_id)

    wanted = set(tag_ids)
    selected: list[Contact] = []
    for contact_id, contact in by_contact.items():
        has = tags_by_contact.get(contact_id, set())
        match = has == wanted or wanted.issubset(has) if payload.audience.mode == "intersect" else bool(has & wanted)
        if match:
            selected.append(contact)

    ignore_ids = set(payload.audience.ignore.contactIds)
    ignore_phones = {p.strip() for p in payload.audience.ignore.phones if p.strip()}
    out = []
    seen: set[str] = set()
    for contact in selected:
        if contact.id in ignore_ids or (contact.phone and contact.phone in ignore_phones):
            continue
        if contact.id in seen:
            continue
        seen.add(contact.id)
        out.append(contact)
    return out


def send_broadcast(db: Session, config: Settings, payload: BroadcastSendIn) -> BroadcastSendOut:
    catalog = {t.name: t for t in _CATALOG}
    template = catalog.get(payload.message.templateName)

    # Load synced template components (needed for Kipps send shape).
    from kflow_db import WhatsAppTemplate
    db_template = db.scalar(select(WhatsAppTemplate).where(WhatsAppTemplate.name == payload.message.templateName))

    # Generic fallback for synced WhatsApp templates not in the hardcoded catalog.
    if template is None:
        body_keys = sorted(
            [k for k in payload.message.templateVariables.keys() if k.startswith("body_")],
            key=lambda k: int(k.split("_", 1)[1]) if k.split("_", 1)[1].isdigit() else 999,
        )
        fields = [BroadcastTemplateFieldOut(key=k, label=k, placeholder=k) for k in body_keys]
        has_image = bool((payload.message.templateVariables.get("image_url") or "").strip()) or "image_url" in payload.message.templateVariables
        if has_image:
            fields.insert(0, BroadcastTemplateFieldOut(key="image_url", label="Header image URL", placeholder="https://..."))
        template = BroadcastTemplateOut(
            name=payload.message.templateName,
            label=payload.message.templateName,
            description="Synced WhatsApp template",
            kind="course_launch" if (payload.message.templateName == "course_launch" and has_image) else "body",
            headerImage=has_image,
            fields=fields,
        )

    has_numbered_body = any(k.startswith("body_") for k in payload.message.templateVariables.keys())
    if has_numbered_body:
        # Generic numbered-body path (from synced template UI).
        if "image_url" in payload.message.templateVariables and not (payload.message.templateVariables.get("image_url") or "").strip():
            raise ApiError(400, "MISSING_VALUE", "Missing value: Header image URL")
        body_keys = sorted(
            [k for k in payload.message.templateVariables.keys() if k.startswith("body_")],
            key=lambda k: int(k.split("_", 1)[1]) if k.split("_", 1)[1].isdigit() else 999,
        )
        for key in body_keys:
            if not (payload.message.templateVariables.get(key) or "").strip():
                raise ApiError(400, "MISSING_VALUE", f"Missing value: {{{{{key.split('_',1)[1]}}}}}")
    else:
        for field in template.fields:
            if field.required and not (payload.message.templateVariables.get(field.key) or "").strip():
                raise ApiError(400, "MISSING_VALUE", f"Missing value: {field.label}")

    recipients = _resolve_audience(db, payload)
    if not recipients:
        raise ApiError(400, "EMPTY_AUDIENCE", "No recipients after filters")

    client = _client(config)
    results: list[BroadcastSendResultOut] = []

    for contact in recipients:
        phone = (contact.phone or "").strip()
        name = (contact.name or "").strip()
        email = (getattr(contact, "email", "") or "").strip()
        if not phone:
            results.append(BroadcastSendResultOut(contactId=contact.id, phone=phone, name=name, status="skipped", detail="Missing phone"))
            continue
        try:
            if template.kind == "course_launch" and template.name == "course_launch" and not has_numbered_body:
                client.messages.send_course_launch(
                    agent_uuid=config.kipps_agent_uuid,
                    whatsapp_number=config.kipps_whatsapp_number,
                    to=phone,
                    image_url=_render(payload.message.templateVariables.get("image_url", ""), name=name, phone=phone, email=email),
                    learner_name=_render("{{name}}", name=name, phone=phone, email=email),
                    requested_topic=_render(payload.message.templateVariables.get("requested_topic", ""), name=name, phone=phone, email=email),
                    course_title=_render(payload.message.templateVariables.get("course_title", ""), name=name, phone=phone, email=email),
                    price=_render(payload.message.templateVariables.get("price", ""), name=name, phone=phone, email=email),
                    early_bird_until=_render(payload.message.templateVariables.get("early_bird_until", ""), name=name, phone=phone, email=email),
                )
            else:
                body_keys = sorted(
                    [k for k in payload.message.templateVariables.keys() if k.startswith("body_")],
                    key=lambda k: int(k.split("_", 1)[1]) if k.split("_", 1)[1].isdigit() else 999,
                )
                if body_keys:
                    values = [_render(payload.message.templateVariables.get(k, ""), name=name, phone=phone, email=email) for k in body_keys]
                else:
                    values = [_render(payload.message.templateVariables.get(f.key, ""), name=name, phone=phone, email=email) for f in template.fields if f.key != "image_url"]

                params: dict[str, object] = {}
                if values:
                    params["body"] = values

                header_url = (payload.message.templateVariables.get("image_url") or "").strip()
                if header_url:
                    # Kipps expects header param as [{"type":"image","link":"..."}] (verified live).
                    params["header"] = [{"type": "image", "link": _render(header_url, name=name, phone=phone, email=email)}]

                template_components = (db_template.components if db_template and db_template.components else None)

                client.messages.send_template(
                    agent_uuid=config.kipps_agent_uuid,
                    whatsapp_number=config.kipps_whatsapp_number,
                    to=phone,
                    template_name=template.name,
                    parameters=params or None,
                    template_components=template_components,
                )
        except (KippsError, ValueError, KeyError) as exc:
            logger.warning("Broadcast send failed", extra={"template": template.name, "error_type": type(exc).__name__})
            detail = str(exc).strip() or type(exc).__name__
            if len(detail) > 300:
                detail = detail[:297] + "..."
            results.append(BroadcastSendResultOut(contactId=contact.id, phone=phone, name=name, status="failed", detail=detail))
        else:
            results.append(BroadcastSendResultOut(contactId=contact.id, phone=phone, name=name, status="accepted", detail=""))

    return BroadcastSendOut(
        templateName=template.name,
        audienceCount=len(recipients),
        accepted=sum(1 for r in results if r.status == "accepted"),
        failed=sum(1 for r in results if r.status == "failed"),
        skipped=sum(1 for r in results if r.status == "skipped"),
        results=results,
    )
