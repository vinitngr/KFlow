from __future__ import annotations

from html import escape

from .message import EmailMessage

_BUTTON = (
    '<a href="{url}" style="display:inline-block;background:#4f46e5;color:#ffffff;'
    'font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:14px;'
    'padding:11px 22px;border-radius:8px;text-decoration:none;">{label}</a>'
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
