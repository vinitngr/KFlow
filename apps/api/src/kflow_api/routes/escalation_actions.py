"""Browser-facing signed email links for escalations.

These routes are intentionally public: the HMAC-signed token is the credential,
because the recipient clicks from an email client without a KFlow session.
"""

from __future__ import annotations

from html import escape

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.dependencies import get_db, get_settings
from kflow_api.plugins.errors import ApiError
from kflow_api.services.auth import get_user_by_id
from kflow_api.services.escalation_links import (
    ACTION_OPEN,
    EmailLinkConfigError,
    EmailLinkError,
    verify_escalation_action,
)
from kflow_api.services.escalations import chat_url, open_from_email, resolve_from_email

router = APIRouter()

_PAGE_HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
}


def _page(status_code: int, title: str, message: str) -> HTMLResponse:
    html = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)} — KFlow</title></head>"
        '<body style="margin:0;min-height:100vh;display:grid;place-items:center;'
        "background:#f6f7f9;font-family:Arial,Helvetica,sans-serif;color:#111827;\">"
        '<main style="max-width:460px;margin:24px;padding:28px;background:#fff;'
        'border:1px solid #e5e7eb;border-radius:12px;text-align:center;">'
        f'<h1 style="margin:0 0 10px;font-size:20px;">{escape(title)}</h1>'
        f'<p style="margin:0;font-size:14px;line-height:1.55;color:#4b5563;">{escape(message)}</p>'
        "</main></body></html>"
    )
    return HTMLResponse(content=html, status_code=status_code, headers=_PAGE_HEADERS)


@router.get("/escalations/{token}", response_model=None)
def escalation_email_action(
    token: str,
    db: Session = Depends(get_db),
    config: Settings = Depends(get_settings),
) -> Response:
    try:
        action = verify_escalation_action(config, token)
    except EmailLinkConfigError:
        return _page(
            503,
            "Link unavailable",
            "Email action links are not configured on this server.",
        )
    except EmailLinkError:
        return _page(
            400,
            "Link expired or invalid",
            "Ask for a fresh escalation email, or use your KFlow notifications.",
        )

    user = get_user_by_id(db, action.user_id)
    if user is None or not user.is_active:
        return _page(
            403,
            "Account unavailable",
            "This team account can no longer act on the escalation.",
        )

    if action.action == ACTION_OPEN:
        try:
            phone = open_from_email(db, action.escalation_id, user)
            destination = chat_url(config, phone)
        except ApiError as exc:
            return _page(exc.status_code, "Could not open chat", exc.message)
        return RedirectResponse(destination, status_code=302, headers=_PAGE_HEADERS)

    try:
        resolve_from_email(db, action.escalation_id, user)
    except ApiError as exc:
        return _page(exc.status_code, "Could not resolve escalation", exc.message)
    return _page(
        200,
        "Escalation resolved",
        "Marked resolved. The chat is no longer in anyone's open load.",
    )
