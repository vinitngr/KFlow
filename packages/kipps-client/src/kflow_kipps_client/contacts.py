"""Contact resource for the Kipps contacts API (contacts + contact tags)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING
from urllib.parse import quote

from .endpoints import KippsEndpoints
from .schemas import (
    Contact,
    ContactCreate,
    ContactList,
    ContactUpdate,
    Tag,
    TagCreate,
    TagUpdate,
)

if TYPE_CHECKING:
    from .client import KippsClient


def _tag_name(tag: Tag | str) -> str:
    return tag.name if isinstance(tag, Tag) else tag


def _tag_names(tags: Iterable[Tag | str]) -> list[str]:
    return list(dict.fromkeys(_tag_name(tag) for tag in tags))


class ContactsResource:
    def __init__(self, client: KippsClient, endpoints: KippsEndpoints) -> None:
        self._client = client
        self._endpoints = endpoints

    def list(
        self,
        *,
        page: int | None = None,
        page_size: int | None = None,
        search: str | None = None,
    ) -> ContactList:
        params: dict[str, int | str] = {}
        if page is not None:
            params["page"] = page
        if page_size is not None:
            params["page_size"] = page_size
        if search is not None:
            params["search"] = search
        data = self._client.request("GET", self._endpoints.contacts, params=params or None)
        return self._client.parse(ContactList, data)

    def get_by_phone(self, phone_number: str) -> Contact:
        path = self._endpoints.contact_by_phone.format(
            phone_number=quote(phone_number, safe="+")
        )
        data = self._client.request("GET", path)
        return self._client.parse(Contact, data)

    def find_by_phone(self, phone_number: str) -> Contact | None:
        """Existing contact, or None when Kipps returns its empty lookup shape."""
        contact = self.get_by_phone(phone_number)
        return contact if contact.id is not None else None

    def create(self, payload: ContactCreate) -> Contact:
        data = self._client.request(
            "POST",
            self._endpoints.contacts,
            json=payload.model_dump(mode="json", exclude_unset=True),
        )
        return self._client.parse(Contact, data)

    def update(self, contact_id: str | int, payload: ContactUpdate) -> Contact:
        path = self._endpoints.contact_detail.format(contact_id=contact_id)
        data = self._client.request(
            "PATCH",
            path,
            json=payload.model_dump(mode="json", exclude_unset=True),
        )
        return self._client.parse(Contact, data)

    def delete(self, contact_id: str | int) -> None:
        path = self._endpoints.contact_detail.format(contact_id=contact_id)
        self._client.request("DELETE", path)

    def set_tags(self, contact_id: str | int, tags: Iterable[Tag | str]) -> Contact:
        """Replace the contact's Kipps tags with the given tag names."""
        return self.update(contact_id, ContactUpdate(tags=_tag_names(tags)))

    def add_tags(self, contact: Contact, tags: Iterable[Tag | str]) -> Contact:
        """Merge tag names into the contact's known tags (full-array PATCH)."""
        merged = _tag_names(contact.tags)
        seen = set(merged)
        for name in _tag_names(tags):
            if name not in seen:
                merged.append(name)
                seen.add(name)
        return self.update(contact.id, ContactUpdate(tags=merged))

    def add_tag(self, contact: Contact, tag: Tag | str) -> Contact:
        return self.add_tags(contact, [tag])

    def remove_tags(self, contact: Contact, tags: Iterable[Tag | str]) -> Contact:
        drop = set(_tag_names(tags))
        kept = [name for name in _tag_names(contact.tags) if name not in drop]
        return self.update(contact.id, ContactUpdate(tags=kept))

    def remove_tag(self, contact: Contact, tag: Tag | str) -> Contact:
        return self.remove_tags(contact, [tag])

    def list_tags(self) -> list[Tag]:
        data = self._client.request("GET", self._endpoints.tags)
        return self._client.parse_list(Tag, data)

    def ensure_tag(self, name: str) -> Tag:
        """Return the Kipps tag with this name, creating it only if absent."""
        existing = next((tag for tag in self.list_tags() if tag.name == name), None)
        if existing is not None:
            return existing
        return self.create_tag(name)

    def create_tag(self, name: str) -> Tag:
        payload = TagCreate(name=name)
        data = self._client.request(
            "POST",
            self._endpoints.tags,
            json=payload.model_dump(mode="json", exclude_unset=True),
        )
        return self._client.parse(Tag, data)

    def rename_tag(self, tag_id: str | int, name: str) -> Tag:
        payload = TagUpdate(name=name)
        path = self._endpoints.tag_detail.format(tag_id=tag_id)
        data = self._client.request(
            "PATCH",
            path,
            json=payload.model_dump(mode="json", exclude_unset=True),
        )
        return self._client.parse(Tag, data)

    def delete_tag(self, tag_id: str | int) -> None:
        path = self._endpoints.tag_detail.format(tag_id=tag_id)
        self._client.request("DELETE", path)
