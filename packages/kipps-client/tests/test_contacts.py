from __future__ import annotations

from typing import Any, Mapping

import pytest
from kflow_kipps_client import (
    Contact,
    ContactCreate,
    ContactUpdate,
    HttpResponse,
    KippsApiError,
    KippsClient,
    KippsConfig,
    KippsConfigError,
    KippsEndpoints,
    KippsResponseError,
    KippsTimeoutError,
    Tag,
)

CONFIG = KippsConfig(base_url="https://backend.kipps.ai", api_key="test-key")

TAG_1 = {"id": "t-1", "name": "kubernetes-waitlist"}
TAG_2 = {"id": "t-2", "name": "refund"}
TAG_3 = {"id": "t-3", "name": "rust-waitlist"}

CONTACT = {
    "id": "52b38f3d-29e1-4b15-a1f3-91e88b63f761",
    "first_name": "Aarav",
    "last_name": "Sharma",
    "phone_number": "919876543210",
    "email": "aarav@example.com",
    "tags": [TAG_1, TAG_2],
    "custom_fields": {"course_interest": "kubernetes"},
    "source": "WHATSAPP",
    "assignee": "a3f1c2d0-8e4b-4b1a-9f2c-1234567890ab",
    "assignee_name": "Vinit",
    "created_at": "2026-12-01T10:00:00Z",
    "updated_at": "2026-12-16T12:00:00Z",
}

PHONE_VIEW = {
    "id": "52b38f3d-29e1-4b15-a1f3-91e88b63f761",
    "email": None,
    "tags": ["kubernetes-waitlist"],
    "custom_fields": {},
    "source": "WHATSAPP",
}


class FakeTransport:
    def __init__(self, *responses: HttpResponse | Exception) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def request(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        headers: Mapping[str, str] | None = None,
        timeout: float,
    ) -> HttpResponse:
        self.calls.append(
            {
                "method": method,
                "url": url,
                "params": dict(params) if params else None,
                "json": json,
                "headers": dict(headers or {}),
                "timeout": timeout,
            }
        )
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def make_client(*responses: HttpResponse | Exception) -> tuple[KippsClient, FakeTransport, list[float]]:
    transport = FakeTransport(*responses)
    sleeps: list[float] = []
    client = KippsClient(CONFIG, transport=transport, sleep=sleeps.append)
    return client, transport, sleeps


def test_config_requires_base_url_and_token() -> None:
    with pytest.raises(KippsConfigError):
        KippsConfig(base_url="", api_key="key")
    with pytest.raises(KippsConfigError):
        KippsConfig(base_url="https://backend.kipps.ai", api_key="")


def test_credential_test_auth_header_and_url() -> None:
    client, transport, _ = make_client(
        HttpResponse(200, {"message": "Credentials are valid."})
    )
    result = client.credential_test()
    assert result.message == "Credentials are valid."
    call = transport.calls[0]
    assert call["method"] == "GET"
    assert call["url"] == "https://backend.kipps.ai/tenant/credential-test/"
    assert call["headers"]["Authorization"] == "Api-Key test-key"
    assert call["timeout"] == 10.0


def test_custom_endpoints_override_defaults() -> None:
    config = KippsConfig(
        base_url="https://example.test",
        api_key="key",
        endpoints=KippsEndpoints(contacts="/custom/contacts/"),
    )
    transport = FakeTransport(HttpResponse(200, {"count": 0, "results": []}))
    client = KippsClient(config, transport=transport)
    client.contacts.list()
    assert transport.calls[0]["url"] == "https://example.test/custom/contacts/"


def test_list_contacts_sends_pagination_and_search() -> None:
    client, transport, _ = make_client(
        HttpResponse(200, {"count": 1, "next": None, "previous": None, "results": [CONTACT]})
    )
    page = client.contacts.list(page=2, page_size=50, search="98765")
    assert page.count == 1
    contact = page.results[0]
    assert contact.id == CONTACT["id"]
    assert isinstance(contact.tags[0], Tag)
    assert contact.tags[0].name == "kubernetes-waitlist"
    assert transport.calls[0]["params"] == {"page": 2, "page_size": 50, "search": "98765"}


def test_get_contact_by_phone_parses_sparse_live_shape() -> None:
    client, transport, _ = make_client(HttpResponse(200, PHONE_VIEW))
    contact = client.contacts.get_by_phone("+919876543210")
    assert contact.id == PHONE_VIEW["id"]
    assert contact.phone_number is None
    assert contact.tags == ["kubernetes-waitlist"]
    assert transport.calls[0]["url"] == (
        "https://backend.kipps.ai/api/v1/contacts/view-details/+919876543210/"
    )


def test_unknown_phone_lookup_returns_empty_contact_and_find_returns_none() -> None:
    empty = {
        "id": None,
        "email": None,
        "tags": [],
        "custom_fields": {},
        "source": None,
    }
    client, _, _ = make_client(HttpResponse(200, empty), HttpResponse(200, empty))
    contact = client.contacts.get_by_phone("+919000000000")
    assert contact.id is None
    assert client.contacts.find_by_phone("+919000000000") is None


def test_create_contact_sends_only_set_fields() -> None:
    client, transport, _ = make_client(HttpResponse(201, CONTACT))
    payload = ContactCreate(
        phone_number="919876543210", first_name="Aarav", source="MANUAL"
    )
    contact = client.contacts.create(payload)
    assert contact.id == CONTACT["id"]
    assert transport.calls[0]["method"] == "POST"
    assert transport.calls[0]["json"] == {
        "phone_number": "919876543210",
        "first_name": "Aarav",
        "source": "MANUAL",
    }


def test_update_contact_sends_partial_patch_with_tag_names() -> None:
    client, transport, _ = make_client(
        HttpResponse(200, {**CONTACT, "tags": [TAG_1, TAG_2, TAG_3]})
    )
    contact = Contact.model_validate(CONTACT)
    updated = client.contacts.update(
        contact.id, ContactUpdate(tags=["kubernetes-waitlist", "refund", "rust-waitlist"])
    )
    assert [tag.name for tag in updated.tags] == [
        "kubernetes-waitlist",
        "refund",
        "rust-waitlist",
    ]
    assert transport.calls[0]["method"] == "PATCH"
    assert transport.calls[0]["url"] == (
        "https://backend.kipps.ai/api/v1/contacts/contacts/52b38f3d-29e1-4b15-a1f3-91e88b63f761/"
    )
    assert transport.calls[0]["json"] == {
        "tags": ["kubernetes-waitlist", "refund", "rust-waitlist"]
    }


def test_add_tag_merges_with_existing_tag_names() -> None:
    client, transport, _ = make_client(
        HttpResponse(200, {**CONTACT, "tags": [TAG_1, TAG_2, TAG_3]}),
        HttpResponse(200, {**CONTACT, "tags": [TAG_1, TAG_2]}),
    )
    contact = Contact.model_validate(CONTACT)
    tag = Tag.model_validate(TAG_3)
    client.contacts.add_tag(contact, tag)
    assert transport.calls[0]["json"] == {
        "tags": ["kubernetes-waitlist", "refund", "rust-waitlist"]
    }
    # Existing name is not duplicated.
    client.contacts.add_tag(contact, "refund")
    assert transport.calls[1]["json"] == {"tags": ["kubernetes-waitlist", "refund"]}


def test_remove_tag_keeps_other_tags() -> None:
    client, transport, _ = make_client(
        HttpResponse(200, {**CONTACT, "tags": [TAG_2]})
    )
    contact = Contact.model_validate(CONTACT)
    updated = client.contacts.remove_tag(contact, "kubernetes-waitlist")
    assert [tag.name for tag in updated.tags] == ["refund"]
    assert transport.calls[0]["json"] == {"tags": ["refund"]}


def test_set_tags_uses_names_and_dedupes() -> None:
    client, transport, _ = make_client(
        HttpResponse(200, {**CONTACT, "tags": [TAG_1, TAG_2]})
    )
    client.contacts.set_tags(CONTACT["id"], [Tag.model_validate(TAG_1), "refund", "refund"])
    assert transport.calls[0]["json"] == {"tags": ["kubernetes-waitlist", "refund"]}


def test_delete_contact_and_tag_send_delete() -> None:
    client, transport, _ = make_client(HttpResponse(204), HttpResponse(204))
    assert client.contacts.delete("52b38f3d-29e1-4b15-a1f3-91e88b63f761") is None
    assert transport.calls[0]["method"] == "DELETE"
    assert transport.calls[0]["url"] == (
        "https://backend.kipps.ai/api/v1/contacts/contacts/52b38f3d-29e1-4b15-a1f3-91e88b63f761/"
    )
    client.contacts.delete_tag("t-7")
    assert transport.calls[1]["method"] == "DELETE"
    assert transport.calls[1]["url"] == "https://backend.kipps.ai/api/v1/contacts/tags/t-7/"


def test_contact_tag_endpoints() -> None:
    tags = [TAG_1, TAG_2]
    client, transport, _ = make_client(
        HttpResponse(200, tags),
        HttpResponse(201, TAG_3),
        HttpResponse(200, {**TAG_3, "name": "rust-microservices-waitlist"}),
    )
    listed = client.contacts.list_tags()
    assert [tag.name for tag in listed] == ["kubernetes-waitlist", "refund"]
    created = client.contacts.create_tag("rust-waitlist")
    assert created.id == "t-3"
    assert transport.calls[1]["json"] == {"name": "rust-waitlist"}
    renamed = client.contacts.rename_tag(created.id, "rust-microservices-waitlist")
    assert renamed.name == "rust-microservices-waitlist"
    assert transport.calls[2]["method"] == "PATCH"
    assert transport.calls[2]["url"] == "https://backend.kipps.ai/api/v1/contacts/tags/t-3/"


def test_ensure_tag_reuses_existing_or_creates_missing() -> None:
    client, transport, _ = make_client(
        HttpResponse(200, [{"id": "t-1", "name": "enrolled-crs-01"}]),
        HttpResponse(200, [{"id": "t-1", "name": "enrolled-crs-01"}]),
        HttpResponse(201, {"id": "t-7", "name": "rust-waitlist"}),
    )
    assert client.contacts.ensure_tag("enrolled-crs-01").id == "t-1"
    assert transport.calls[0]["method"] == "GET"
    assert client.contacts.ensure_tag("rust-waitlist").id == "t-7"
    assert transport.calls[2]["method"] == "POST"
    assert transport.calls[2]["json"] == {"name": "rust-waitlist"}


def test_api_error_does_not_retry_client_error() -> None:
    client, transport, sleeps = make_client(
        HttpResponse(400, {"detail": "phone_number is required"})
    )
    with pytest.raises(KippsApiError) as caught:
        client.contacts.create(ContactCreate(phone_number="910000000000"))
    assert caught.value.status_code == 400
    assert caught.value.message == "phone_number is required"
    assert len(transport.calls) == 1
    assert sleeps == []


def test_server_error_retries_then_succeeds() -> None:
    client, transport, sleeps = make_client(
        HttpResponse(500, {"detail": "boom"}),
        HttpResponse(200, PHONE_VIEW),
    )
    contact = client.contacts.get_by_phone("919876543210")
    assert contact.id == PHONE_VIEW["id"]
    assert len(transport.calls) == 2
    assert len(sleeps) == 1


def test_timeout_retries_then_raises() -> None:
    client, transport, sleeps = make_client(
        KippsTimeoutError("timed out"),
        KippsTimeoutError("timed out"),
        KippsTimeoutError("timed out"),
    )
    with pytest.raises(KippsTimeoutError):
        client.contacts.get_by_phone("919876543210")
    assert len(transport.calls) == 3
    assert len(sleeps) == 2


def test_unexpected_shape_raises_response_error() -> None:
    client, _, _ = make_client(HttpResponse(200, {"unexpected": True}))
    with pytest.raises(KippsResponseError):
        client.contacts.get_by_phone("919876543210")

    client, _, _ = make_client(HttpResponse(200, {"not": "a list"}))
    with pytest.raises(KippsResponseError):
        client.contacts.list_tags()
