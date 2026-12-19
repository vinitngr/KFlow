from .brevo import BrevoSender
from .console import ConsoleSender
from .factory import BUILDERS, EmailConfigError, EmailProviderConfig, available_providers, create_sender
from .message import EmailMessage
from .sender import EmailSendError, EmailSender, SendResult
from .templates import escalation_email, invite_email

__all__ = [
    "BrevoSender",
    "BUILDERS",
    "ConsoleSender",
    "EmailConfigError",
    "EmailMessage",
    "EmailProviderConfig",
    "EmailSendError",
    "EmailSender",
    "SendResult",
    "available_providers",
    "create_sender",
    "escalation_email",
    "invite_email",
]
