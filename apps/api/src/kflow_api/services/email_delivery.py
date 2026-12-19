from __future__ import annotations

from kflow_email import EmailMessage, EmailProviderConfig, EmailSender, create_sender
from kflow_db import WorkspaceSettings
from sqlalchemy.orm import Session

from kflow_api.config import Settings

from .settings import brevo_key_of, get_workspace_settings


def build_sender(db: Session, config: Settings) -> tuple[EmailSender, WorkspaceSettings]:
    """Resolve the currently configured provider into a ready-to-use sender.

    Raises EmailConfigError (from kflow_email) when the selected provider's
    credentials are missing — routes translate that into a clean API error.
    """
    ws = get_workspace_settings(db, config)
    sender = create_sender(
        EmailProviderConfig(
            provider=ws.email_provider,
            from_name=ws.email_from_name or config.email_from_name,
            from_address=ws.email_from_address or "",
            brevo_api_key=brevo_key_of(ws, config),
        )
    )
    return sender, ws


def send_test_email(sender: EmailSender, *, to: str, workspace_name: str):
    message = EmailMessage(
        to=(to,),
        subject=f"[{workspace_name}] KFlow test email",
        text=(
            "This is a test email sent from KFlow settings.\n\n"
            "If you are reading this in your inbox, email delivery works."
        ),
    )
    return sender.send(message)
