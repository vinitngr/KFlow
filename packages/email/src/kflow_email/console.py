from __future__ import annotations

import logging

from .message import EmailMessage
from .sender import SendResult

logger = logging.getLogger("kflow.email")


class ConsoleSender:
    """Development sender: logs the email instead of delivering it.

    Chosen by default so no email ever leaves the machine until a real
    provider is configured. Never raises EmailSendError.
    """

    provider = "console"

    def __init__(self, from_name: str = "") -> None:
        self.from_name = from_name

    async def send(self, message: EmailMessage) -> SendResult:
        logger.info(
            "Email (console sender, not delivered): to=%s subject=%r from=%s\n%s",
            ", ".join(message.to),
            message.subject,
            self.from_name or "(unset)",
            message.text,
        )
        return SendResult(
            provider=self.provider,
            delivered=False,
            detail="Logged only — set KFLOW_BREVO_API_KEY on the server to deliver email",
        )
