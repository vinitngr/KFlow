"""Outbound WhatsApp template sending for the Kipps messaging API."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .endpoints import KippsEndpoints
from .schemas import (
    TemplateSendAgentRequest,
    TemplateSendRequest,
    TemplateSendResponse,
)

if TYPE_CHECKING:
    from .client import KippsClient


class MessagesResource:
    def __init__(self, client: KippsClient, endpoints: KippsEndpoints) -> None:
        self._client = client
        self._endpoints = endpoints

    def send_template(
        self,
        *,
        agent_uuid: str,
        to: str,
        template_name: str,
        parameters: str | dict[str, Any] | None = None,
        conversation_id: str | None = None,
        template_components: str | list[dict[str, Any]] | None = None,
        whatsapp_number: str | None = None,
    ) -> TemplateSendResponse:
        """Send a template, using the agent endpoint when sender number is set.

        Passing `whatsapp_number` selects /integrations/whatsapp-agent/ and
        includes it in the body; omitting it selects /integrations/external/.
        Per kipps-config/BUGS.md the agent JSON path is the working live one.
        """
        fields: dict[str, Any] = {
            "agent_uuid": agent_uuid,
            "to": to,
            "template_name": template_name,
            "parameters": parameters,
            "conversation_id": conversation_id,
            "template_components": template_components,
        }
        if whatsapp_number is None:
            path = self._endpoints.send_template
            payload: TemplateSendRequest = TemplateSendRequest(**fields)
        else:
            path = self._endpoints.send_template_agent
            payload = TemplateSendAgentRequest(
                **fields, whatsapp_number=whatsapp_number
            )

        data = self._client.request(
            "POST",
            path,
            json=payload.model_dump(mode="json", exclude_none=True),
        )
        return self._client.parse(TemplateSendResponse, data)
