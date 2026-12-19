from __future__ import annotations

from html import escape

from .message import EmailMessage

_BUTTON = (
    '<a href="{url}" style="display:inline-block;background:#4f46e5;color:#ffffff;'
    'font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:14px;'
    'padding:11px 22px;border-radius:8px;text-decoration:none;">{label}</a>'
)
_SECONDARY_BUTTON = (
    '<a href="{url}" style="display:inline-block;background:#ffffff;color:#374151;'
    'border:1px solid #d1d5db;font-family:Arial,Helvetica,sans-serif;font-size:14px;'
    'line-height:14px;padding:10px 21px;border-radius:8px;text-decoration:none;">{label}</a>'
)


def invite_email(
    *,
    to: str,
    workspace_name: str,
    inviter_name: str,
    setup_url: str,
) -> EmailMessage:
    """Invitation for a new team member: set your password and sign in.

    The setup link is single-use and short-lived (the API's password-token
    TTL); resending the invite generates a fresh one.
    """
    ws = workspace_name.strip() or "KFlow"
    who = inviter_name.strip() or "the team"
    subject = f"You're invited to {ws} on KFlow"
    text = (
        f"Hi there,\n\n"
        f"{who} invited you to join {ws} on KFlow.\n\n"
        f"Set your password to activate your account:\n"
        f"{setup_url}\n\n"
        f"The link works once and expires soon — if it has expired, ask "
        f"{who} to resend the invite.\n\n"
        f"— {ws}"
    )
    button = _BUTTON.format(url=escape(setup_url, quote=True), label="Set your password")
    html = (
        f'<div style="font-family:Arial,Helvetica,sans-serif;max-width:520px;margin:0 auto;">'
        f'<h2 style="margin:0 0 12px;font-size:19px;">You&#39;re invited to {escape(ws)}</h2>'
        f"<p style=\"margin:0 0 18px;font-size:14px;line-height:1.55;color:#374151;\">"
        f"{escape(who)} invited you to join <b>{escape(ws)}</b> on KFlow. "
        f"Set your password to activate your account.</p>"
        f"<p style=\"margin:0 0 18px;\">{button}</p>"
        f"<p style=\"margin:0;font-size:12px;color:#6b7280;\">This link works once and "
        f"expires soon. If it has expired, ask {escape(who)} to resend the invite.</p>"
        f"</div>"
    )
    return EmailMessage(to=(to,), subject=subject, text=text, html=html)


def escalation_email(
    *,
    to: str,
    workspace_name: str,
    learner_name: str | None,
    phone: str,
    priority: str,
    tags: list[str],
    summary: str,
    open_url: str,
    resolve_url: str,
    link_ttl_hours: int,
) -> EmailMessage:
    """Escalation alert with personal claim / resolve links.

    The recipient can claim the chat straight from their inbox (which assigns
    it to them and opens the Kipps inbox) or mark it resolved without signing
    in to KFlow. Both links carry a signed token bound to this recipient.
    """
    ws = workspace_name.strip() or "KFlow"
    name = (learner_name or "").strip() or "Unknown"
    tag_text = ", ".join(tags) or "None"
    hours = max(1, link_ttl_hours)
    subject = f"[{ws}] New learner escalation ({priority})"
    text = (
        "A learner needs help.\n\n"
        f"Name: {name}\n"
        f"Phone: {phone}\n"
        f"Priority: {priority}\n"
        f"Tags: {tag_text}\n\n"
        f"Summary: {summary}\n\n"
        f"Open chat & claim:\n{open_url}\n\n"
        f"Mark resolved:\n{resolve_url}\n\n"
        f"These links are personal to you and expire in {hours} hours. "
        "You can also claim or resolve from your KFlow notifications.\n\n"
        f"— {ws}"
    )
    open_button = _BUTTON.format(
        url=escape(open_url, quote=True), label="Open chat &amp; claim"
    )
    resolve_button = _SECONDARY_BUTTON.format(
        url=escape(resolve_url, quote=True), label="Mark resolved"
    )
    summary_html = escape(summary).replace("\n", "<br>")
    html = (
        f'<div style="font-family:Arial,Helvetica,sans-serif;max-width:560px;margin:0 auto;">'
        f'<h2 style="margin:0 0 12px;font-size:19px;">New learner escalation</h2>'
        f'<p style="margin:0 0 16px;font-size:14px;line-height:1.55;color:#374151;">'
        f"A learner needs help in <b>{escape(ws)}</b>.</p>"
        f'<table style="border-collapse:collapse;margin:0 0 16px;font-size:13px;color:#374151;">'
        f'<tr><td style="padding:3px 12px 3px 0;color:#6b7280;">Name</td><td style="padding:3px 0;">{escape(name)}</td></tr>'
        f'<tr><td style="padding:3px 12px 3px 0;color:#6b7280;">Phone</td><td style="padding:3px 0;">{escape(phone)}</td></tr>'
        f'<tr><td style="padding:3px 12px 3px 0;color:#6b7280;">Priority</td><td style="padding:3px 0;">{escape(priority)}</td></tr>'
        f'<tr><td style="padding:3px 12px 3px 0;color:#6b7280;">Tags</td><td style="padding:3px 0;">{escape(tag_text)}</td></tr>'
        f"</table>"
        f'<p style="margin:0 0 16px;font-size:14px;line-height:1.55;color:#374151;">'
        f"<b>Summary:</b> {summary_html}</p>"
        f'<p style="margin:0 0 14px;">{open_button}</p>'
        f'<p style="margin:0 0 18px;">{resolve_button}</p>'
        f'<p style="margin:0;font-size:12px;line-height:1.5;color:#6b7280;">'
        f"These links are personal to you and expire in {hours} hours. "
        f"You can also claim or resolve from your KFlow notifications.</p>"
        f"</div>"
    )
    return EmailMessage(to=(to,), subject=subject, text=text, html=html)
