# Kipps Contacts API (KFlow → Kipps)

Verified against the live Kipps host on 2026-12-16 with the smoke script.
Known Kipps-side mismatches from the original reference are listed in
[`../../kipps-config/BUGS.md`](../../kipps-config/BUGS.md). Wire models live in
`packages/kipps-client/src/kflow_kipps_client/schemas.py`; default paths live in
`endpoints.py` and can be overridden via `KippsConfig(endpoints=KippsEndpoints(...))`.

## Base config and auth

| Item | Live value |
| --- | --- |
| Base URL | `https://backend.kipps.ai` (configurable via `KIPPS_API_BASE_URL`) |
| Auth header | `Authorization: Api-Key <KIPPS_API_KEY>` |
| Content-Type | `application/json` |
| Credential test | Documented `GET /tenant/credential-test/` returns 404; verify auth via `GET /api/v1/contacts/tags/` |

Server-only. Never expose the key to the dashboard or logs.

## Live response shapes

Contact ids and tag ids are **UUID strings**. `source` is a fixed enum
(`MANUAL`, `WHATSAPP`, `CSV`, `META_ADS`, `GOOGLE_ADS`, `ZOHO_CRM`,
`LINKEDIN_ADS`, `GOOGLE_SHEET`, `WEB_CALL`, `PHONE_CALL`, `WORKFLOW_WEBHOOK`,
`VOICE_CALL`, `MCP`).

List/create/update contact response (`tags` are objects):

```json
{
  "id": "52b38f3d-29e1-4b15-a1f3-91e88b63f761",
  "first_name": "Aarav",
  "last_name": "Sharma",
  "phone_number": "919876543210",
  "email": "aarav@example.com",
  "tags": [{ "id": "t-1", "name": "refund", "created_at": "...", "updated_at": "..." }],
  "custom_fields": {},
  "source": "WHATSAPP",
  "assignee": null,
  "assignee_name": "Vinit",
  "created_at": "...",
  "updated_at": "..."
}
```

`GET /view-details/{phone}/` returns a **sparse** contact: `id`, `email`,
`tags` as **tag names** (strings), `custom_fields`, `source` only — no name or
phone fields. An unknown phone returns **HTTP 200** with
`{"id": null, "email": null, "tags": [], "custom_fields": {}, "source": null}`;
use `client.contacts.find_by_phone()` to get `Contact | None`.

### Endpoints

| Method | Path | Notes |
| --- | --- | --- |
| `GET` | `/api/v1/contacts/contacts/` | Paginated list/search. Query: `page`, `page_size`, `search` (phone/name/email). Response `{count, next, previous, results[]}` |
| `GET` | `/api/v1/contacts/view-details/{phone_number}/` | Sparse contact by phone |
| `POST` | `/api/v1/contacts/contacts/` | Create contact; `phone_number` required; `source` enum; live OPTIONS marks `tags`/`custom_fields` read-only on create |
| `PATCH` | `/api/v1/contacts/contacts/{id}/` | Partial update; `tags` is the full replacement array of **tag names** |
| `DELETE` | `/api/v1/contacts/contacts/{id}/` | Delete contact (used for smoke cleanup) |

**Critical rule:** `PATCH` `tags` takes tag **names** (not ids) and replaces
the whole array. Passing an unknown name silently creates a tag with that name.
Always read the contact's current tags, merge/preserve, then PATCH the full
array.

## Tags

| Method | Path | Notes |
| --- | --- | --- |
| `GET` | `/api/v1/contacts/tags/` | Returns JSON array of tags |
| `POST` | `/api/v1/contacts/tags/` | Create tag (`201`): `{"name": "refund"}` |
| `PATCH` | `/api/v1/contacts/tags/{id}/` | Rename tag (`200`): `{"name": "..."}` |
| `DELETE` | `/api/v1/contacts/tags/{id}/` | Delete tag (`204`) |

Tag object: `{id: uuid-string, name, created_at, updated_at}`.

KFlow maps local tag `slug` to the Kipps tag `name`. See
[`../domain/tags.md`](../domain/tags.md) for the mirror algorithm.

## Assignees / custom fields

- `GET /api/v1/contacts/contacts/assignees/` returns a **plain array** of
  `{id: uuid-string, name}` (not paginated as originally documented).
- `GET /api/v1/contacts/custom-fields/` returns an array of custom fields;
  `POST /api/v1/contacts/custom-fields/` creates one with
  `{name, type, options[]}`.

Custom fields are key-value state (e.g. `priority`, `escalation_reason`), not a
grouping mechanism. Use tags for grouping.

## Client surface

```python
from kflow_kipps_client import KippsClient, KippsConfig, ContactCreate, ContactUpdate

client = KippsClient(KippsConfig(base_url=..., api_key=...))

# contacts
client.contacts.list(page=1, page_size=50, search="98765")
contact = client.contacts.get_by_phone("919876543210")
client.contacts.create(ContactCreate(phone_number="919876543210", source="MANUAL"))
client.contacts.update(contact.id, ContactUpdate(email="..."))
client.contacts.delete(contact.id)

# tags: create/find first, then pass Tag (or name) to add/remove
tag = client.contacts.ensure_tag("refund")
client.contacts.add_tag(contact, tag)       # merges names into current tags
client.contacts.remove_tag(contact, tag)    # removes only this name
client.contacts.set_tags(contact.id, ["refund", "chat"])
client.contacts.list_tags()
client.contacts.create_tag("chat")
client.contacts.rename_tag(tag.id, "refund-requested")
client.contacts.delete_tag(tag.id)
```

- No URL strings in resource code; pass custom `KippsEndpoints` to override.
- Client retries timeouts/connection errors/`429`/`5xx` up to `max_retries`.
- Non-2xx → `KippsApiError`; unexpected JSON shape → `KippsResponseError`.
- Unit tests use a fake transport; `scripts/kipps_contacts_smoke.py` verifies
  live behaviour (and cleans up temp contact/tag; does not delete permanent
  Kipps tags).

## Still TBD (other outbound APIs)

Sending text/media, conversations, voice, and events remain `TBD`; template
sending is implemented via `client.messages.send_template` — see
[`client-api.md`](./client-api.md).
