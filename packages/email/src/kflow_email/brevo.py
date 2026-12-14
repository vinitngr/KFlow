from __future__ import annotations

import httpx

from .message import EmailMessage
from .sender import EmailSendError, SendResult

# Brevo's public transactional email API. This is NOT a Kipps contract — it is
# a documented third-party API (https://developers.brevo.com) and therefore
# safe to hardcode here.
DEFAULT_BASE_URL = "https://api.brevo.com"
SEND_PATH = "/v3/smtp/email"


def _brief_error(status_code: int, response: httpx.Response) -> str:
    """One-line upstream error. Brevo's error bodies only carry codes and
    messages, but truncate anyway — never echo a full payload into logs."""
    detail = ""
    try:
        body = response.json()
        if isinstance(body, dict):
            detail = str(body.get("message") or body.get("error") or "")
    except ValueError:
        detail = response.text or ""
    detail = detail.strip().replace("\n", " ")[:160]
    return f"Brevo API returned HTTP {status_code}" + (f": {detail}" if detail else "")


class BrevoSender:
    """Adapter for Brevo's transactional email API over HTTP.

    The API key is injected by the factory from server config; it never
    reaches the dashboard bundle or any log (the redacting logger covers it).
    """

    provider = "brevo"

    def __init__(
        self,
        *,
        api_key: str,
        from_name: str,
        from_address: str,
        base_url: str = DEFAULT_BASE_URL,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 15.0,
    ) -> None:
        if not api_key:
            raise EmailSendError("Brevo sender requires an API key")
        if not from_address:
            raise EmailSendError("Brevo sender requires a from address")
        self.api_key = api_key
        self.from_name = from_name
        self.from_address = from_address
        self.base_url = base_url.rstrip("/")
        self._transport = transport
        self._timeout = timeout

    async def send(self, message: EmailMessage) -> SendResult:
        payload: dict[str, object] = {
            "sender": {"name": self.from_name, "email": self.from_address},
            "to": [{"email": recipient} for recipient in message.to],
            "subject": message.subject,
            "textContent": message.text,
        }
        if message.html is not None:
            payload["htmlContent"] = message.html

        client_kwargs: dict[str, object] = {"timeout": self._timeout}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport
        try:
            async with httpx.AsyncClient(**client_kwargs) as client:  # type: ignore[arg-type]
                response = await client.post(
                    f"{self.base_url}{SEND_PATH}",
                    headers={"api-key": self.api_key, "content-type": "application/json"},
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise EmailSendError(f"Could not reach Brevo: {exc}") from exc

        if response.status_code < 200 or response.status_code >= 300:
            raise EmailSendError(_brief_error(response.status_code, response))

        message_id = None
        try:
            body = response.json()
            raw_id = body.get("messageId")
            if isinstance(raw_id, list) and raw_id:
                message_id = str(raw_id[0])
            elif isinstance(raw_id, str):
                message_id = raw_id
        except ValueError:
            pass
        return SendResult(provider=self.provider, delivered=True, message_id=message_id)
