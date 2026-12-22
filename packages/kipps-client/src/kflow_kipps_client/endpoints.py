"""Kipps contacts API paths. Defaults only; override via KippsConfig.endpoints."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class KippsEndpoints:
    credential_test: str = "/tenant/credential-test/"
    contacts: str = "/api/v1/contacts/contacts/"
    contact_detail: str = "/api/v1/contacts/contacts/{contact_id}/"
    contact_by_phone: str = "/api/v1/contacts/view-details/{phone_number}/"
    tags: str = "/api/v1/contacts/tags/"
    tag_detail: str = "/api/v1/contacts/tags/{tag_id}/"
    send_template: str = "/integrations/external/whatsapp/send-template/"
    send_template_agent: str = "/integrations/whatsapp-agent/send-template/"
    whatsapp_templates: str = "/integrations/get-whatsapp-templates/"
