"""Shared fake Kipps contacts/tags transport for sync tests.

Not a test module: pytest only imports `test_*` files. The fake follows the
verified Kipps contacts/tags API shapes (UUID ids, tag-name PATCH array,
sparse view-details) and keeps state between requests.
"""

from __future__ import annotations

import re
from typing import Any, Mapping
from urllib.parse import unquote, urlparse

from kflow_api.config import Settings
from kflow_db import Base, create_engine_from_url, create_session_factory
from kflow_kipps_client import HttpResponse, KippsClient, KippsConfig, KippsTimeoutError


class FakeKipps:
    def __init__(self) -> None:
        self.tags: dict[str, dict[str, Any]] = {}
        self.contacts: dict[str, dict[str, Any]] = {}
        self.calls: list[tuple[str, str]] = []
        self._next = 0
        self.fail_transport = False

    def add_tag(self, name: str, tag_id: str | None = None) -> dict[str, Any]:
        self._next += 1
        tag_id = tag_id or f"kt-{self._next}"
        tag = {"id": tag_id, "name": name}
        self.tags[tag_id] = tag
        return tag

    def add_contact(
        self,
        phone: str,
        *,
        first_name: str | None = None,
        last_name: str | None = None,
        email: str | None = None,
        source: str = "WHATSAPP",
        tag_names: list[str] | None = None,
    ) -> dict[str, Any]:
        self._next += 1
        contact_id = f"kc-{self._next}"
        tag_ids = []
        for name in tag_names or []:
            tag = next((t for t in self.tags.values() if t["name"] == name), None)
            tag = tag or self.add_tag(name)
            tag_ids.append(tag["id"])
        contact = {
            "id": contact_id,
            "first_name": first_name,
            "last_name": last_name,
            "phone_number": phone,
            "email": email,
            "source": source,
            "tag_ids": tag_ids,
        }
        self.contacts[contact_id] = contact
        return contact

    def _full_contact(self, contact: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": contact["id"],
            "first_name": contact["first_name"],
            "last_name": contact["last_name"],
            "phone_number": contact["phone_number"],
            "email": contact["email"],
            "tags": [dict(self.tags[tag_id]) for tag_id in contact["tag_ids"]],
            "custom_fields": {},
            "source": contact["source"],
            "assignee": None,
            "assignee_name": None,
        }

    def tag_names(self, contact_id: str) -> list[str]:
        contact = self.contacts[contact_id]
        return [self.tags[tag_id]["name"] for tag_id in contact["tag_ids"]]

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
        self.calls.append((method, url))
        if self.fail_transport:
            raise KippsTimeoutError("timed out")
        assert headers and headers.get("Authorization") == "Api-Key test-key"
        path = urlparse(url).path
        tags_path = "/api/v1/contacts/tags/"
        contacts_path = "/api/v1/contacts/contacts/"

        if path == tags_path:
            if method == "GET":
                return HttpResponse(200, list(self.tags.values()))
            if method == "POST":
                assert json is not None
                name = json["name"]
                if any(tag["name"] == name for tag in self.tags.values()):
                    return HttpResponse(400, {"name": ["Tag already exists"]})
                return HttpResponse(201, self.add_tag(name))
        if path.startswith(tags_path):
            tag_id = path[len(tags_path):].strip("/")
            if method == "PATCH":
                assert json is not None
                tag = self.tags.get(tag_id)
                if tag is None:
                    return HttpResponse(404, {"detail": "Not found"})
                tag["name"] = json["name"]
                return HttpResponse(200, dict(tag))
            if method == "DELETE":
                if tag_id not in self.tags:
                    return HttpResponse(404, {"detail": "Not found"})
                del self.tags[tag_id]
                for contact in self.contacts.values():
                    contact["tag_ids"] = [tid for tid in contact["tag_ids"] if tid != tag_id]
                return HttpResponse(204)

        if path.startswith("/api/v1/contacts/view-details/"):
            raw_phone = unquote(path.removeprefix("/api/v1/contacts/view-details/").strip("/"))
            digits = re.sub(r"\D", "", raw_phone)
            contact = next(
                (
                    item
                    for item in self.contacts.values()
                    if re.sub(r"\D", "", item["phone_number"]) == digits
                ),
                None,
            )
            if contact is None:
                # Live Kipps returns 200 with a sparse all-null object, not 404.
                return HttpResponse(
                    200,
                    {"id": None, "email": None, "tags": [], "custom_fields": {}, "source": None},
                )
            return HttpResponse(
                200,
                {
                    "id": contact["id"],
                    "email": contact["email"],
                    "tags": [self.tags[tag_id]["name"] for tag_id in contact["tag_ids"]],
                    "custom_fields": {},
                    "source": contact["source"],
                },
            )

        if path == contacts_path:
            if method == "GET":
                page = int((params or {}).get("page", 1))
                size = int((params or {}).get("page_size", 20))
                all_contacts = list(self.contacts.values())
                start = (page - 1) * size
                chunk = all_contacts[start : start + size]
                return HttpResponse(
                    200,
                    {
                        "count": len(all_contacts),
                        "next": None,
                        "previous": None,
                        "results": [self._full_contact(item) for item in chunk],
                    },
                )
            if method == "POST":
                assert json is not None
                created = self.add_contact(
                    json["phone_number"],
                    first_name=json.get("first_name"),
                    last_name=json.get("last_name"),
                    email=json.get("email"),
                    source=json.get("source") or "MANUAL",
                    tag_names=json.get("tags") or [],
                )
                return HttpResponse(201, self._full_contact(created))
        if path.startswith(contacts_path):
            contact_id = path[len(contacts_path):].strip("/")
            contact = self.contacts.get(contact_id)
            if contact is None:
                return HttpResponse(404, {"detail": "Not found"})
            if method == "PATCH":
                assert json is not None
                if "tags" in json:
                    tag_ids = []
                    for name in json["tags"]:
                        found = next(
                            (t for t in self.tags.values() if t["name"] == name), None
                        )
                        found = found or self.add_tag(name)
                        tag_ids.append(found["id"])
                    contact["tag_ids"] = list(dict.fromkeys(tag_ids))
                return HttpResponse(200, self._full_contact(contact))
            if method == "DELETE":
                del self.contacts[contact_id]
                return HttpResponse(204)
        raise AssertionError(f"Unhandled fake request {method} {url}")


def make_kipps(fake: FakeKipps, *, max_retries: int = 0) -> KippsClient:
    return KippsClient(
        KippsConfig(
            base_url="https://backend.kipps.ai",
            api_key="test-key",
            max_retries=max_retries,
        ),
        transport=fake,
        sleep=lambda _: None,
    )


def session_for_sync_tests():
    engine = create_engine_from_url("sqlite://")
    Base.metadata.create_all(engine)
    return engine, create_session_factory(engine)


def config_for_sync_tests() -> Settings:
    return Settings(
        _env_file=None,
        kipps_api_token="test-key",
        kipps_contact_sync_enabled=True,
        kipps_api_base_url="https://backend.kipps.ai",
    )
