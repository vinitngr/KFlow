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


_BODY_TEMPLATES = {
    "paymentReceived": ("payment_received", 4),
    "paymentFailed": ("payment_failed", 5),
    "paymentLinkExpired": ("payment_link_expired", 5),
    "paymentReminder": ("payment_reminder", 5),
    "demoReminder": ("demo_reminder", 4),
    "classStartingSoon": ("class_reminder", 4),
    "refundReceived": ("refund_received", 3),
    "refundApproved": ("refund_approved", 4),
    "refundRejected": ("refund_rejected", 4),
    "refundNeedsInfo": ("refund_need_info", 4),
    "batchLinkUpdated": ("batch_link_updated", 4),
    "batchChanged": ("batch_changed", 4),
    "batchSwitchConfirmed": ("batch_switch_confirmed", 4),
    "waitlistJoined": ("waitlist_joined", 3),
    "programUpdate": ("program_update", 3),
    "postDemoOffer": ("post_demo_offer", 4),
}


def notification_template_name(event: str) -> str:
    return _BODY_TEMPLATES[event][0]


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

    def send_notification(
        self, *, agent_uuid: str, whatsapp_number: str, to: str,
        event: str, values: tuple[str, ...],
    ) -> TemplateSendResponse:
        """Fill one of our body-only learner templates using the verified agent path."""
        template_name, count = _BODY_TEMPLATES[event]
        if len(values) != count or any(not value for value in values):
            raise ValueError(f"{event} requires {count} non-empty values")
        components = [{"type": "body", "parameters": [
            {"type": "text", "text": value} for value in values
        ]}]
        return self.send_template(
            agent_uuid=agent_uuid, whatsapp_number=whatsapp_number, to=to,
            template_name=template_name, template_components=components,
        )

    def send_course_launch(
        self, *, agent_uuid: str, whatsapp_number: str, to: str,
        image_url: str, learner_name: str, requested_topic: str,
        course_title: str, price: str, early_bird_until: str,
    ) -> TemplateSendResponse:
        """Fill the verified five-variable course_launch image template."""
        components = [
            {"type": "header", "parameters": [{"type": "image", "image": {"link": image_url}}]},
            {"type": "body", "parameters": [
                {"type": "text", "text": value} for value in (
                    learner_name, requested_topic, course_title, price, early_bird_until
                )
            ]},
        ]
        return self.send_template(
            agent_uuid=agent_uuid, whatsapp_number=whatsapp_number, to=to,
            template_name="course_launch", template_components=components,
        )
