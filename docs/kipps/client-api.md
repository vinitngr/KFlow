# Outbound Kipps client (KFlow → Kipps)

> **Status: contacts live-verified.**
>
> **Contacts, tags, assignees, and custom fields** were verified live against
> `https://backend.kipps.ai` on 2026-12-16. Live behaviour and known Kipps-side
> mismatches are in [`contacts-api.md`](./contacts-api.md) and
> [`../../kipps-config/BUGS.md`](../../kipps-config/BUGS.md). They are implemented in
> `packages/kipps-client/`.
>
> **Messaging, templates, conversations, voice, and events** are still **TBD**:
> base URL/auth are now known for the contacts API, but send payloads, response
> fields, idempotency, and error envelopes are not verified.

## Where the wire schemas live

Kipps-owned payloads are defined **only** in
`packages/kipps-client/src/kflow_kipps_client/schemas/` (flat — no subfolders).
One module per payload family:

- `common.py` — credential test, pagination, shared shapes
- `contacts.py` — contact object + create/update requests
- `tags.py` — contact tag object + create/update requests
- `assignees.py` — contact assignees
- `custom_fields.py` — custom field definitions
- `messages.py` — outbound sends: text, template, media (**TBD; not added yet**)
- `events.py` — inbound webhook/event payloads from Kipps (**TBD; not added yet**)

Our inbound contract — the tools and event receiver Kipps calls — stays in
`apps/api/src/kflow_api/schemas/`. Do not put a Kipps-owned shape there, and do
not inline one in a route or service.

## Verified: Contacts / Tags / Assignees / Custom fields

Auth: `Authorization: Api-Key <KIPPS_API_KEY>`. Base URL:
`https://backend.kipps.ai` (configurable). Full endpoint table, payload fields,
and the tag full-array replacement rule are in
[`contacts-api.md`](./contacts-api.md). Client usage and tag sync design are in
[`../domain/tags.md`](../domain/tags.md).

## What we know

- Kipps has its own API.
- KFlow holds a Kipps API token.
- Calls are server-to-server only.
- One Kipps workspace per deployment.
- KFlow needs contacts/tags sync now; send message/template, conversations and
  voice remain future integrations.

## What we do not know (TBD)

| Area | Question | Status |
| --- | --- | --- |
| Base URL | Sandbox and production origins | TBD |
| Versioning | Path prefix, header, or date version | TBD |
| Auth | Header name/format, scopes, rotation | TBD |
| Workspace | Header, path, or inferred from token | TBD |
| Phone number | Required per request or configured | TBD |
| Send text | Method, path, body, response | TBD |
| Send template | Method, path, variables/components, response | TBD |
| Send media | Method, path, link handling | TBD |
| Idempotency | Header/field, retention window | TBD |
| Errors | Shape, codes, retryable statuses | TBD |
| Rate limits | Limits, headers, backoff guidance | TBD |
| Conversations | List/get/mark-read endpoints | TBD |
| Voice | Place-call endpoint and lifecycle | TBD |
| Events | Webhook payloads and signature | TBD |

## What we need from Kipps

Send these questions to the Kipps team; record answers in
[`discovery-log.md`](./discovery-log.md).

1. **Environments** — sandbox and production base URLs.
2. **Versioning** — how breaking changes are introduced.
3. **Auth** — exact header, token type, scopes, expiry, rotation.
4. **Workspace/phone** — how a request identifies the workspace and sender.
5. **Send text** — full request and response example.
6. **Send template** — template naming, language, variable/component mapping,
   approval flow, and a response example.
7. **Send media** — supported kinds, link requirements, size limits.
8. **Idempotency** — how to prevent duplicate sends on retry.
9. **Errors** — error envelope, codes, which statuses are retryable.
10. **Rate limits** — per workspace/recipient, headers, recommended backoff.
11. **Conversations** — list, get, mark-read, assignment.
12. **Voice** — place call, caller id, agent id, lifecycle events.
13. **Events** — names, payloads, signature, retries, replay protection.

## Internal interface (ours, not Kipps' shape)

We can design our own client surface now. It is deliberately narrow so the wire
format can be swapped in one place. It lives in `packages/kipps-client/` and is
called only by the FastAPI API.

The signatures below are **ours**. Python is the API language, so the internal
names are `snake_case`; the wire mapping is decided only after Kipps confirms
their API.

```python
class KippsClient(Protocol):
    def send_text(self, *, to: str, text: str,
                  conversation_id: str | None = None,
                  idempotency_key: str | None = None) -> SendResult: ...

    def send_template(self, *, to: str, name: str, language: str,
                      variables: list[str] | None = None,
                      conversation_id: str | None = None,
                      idempotency_key: str | None = None) -> SendResult: ...

    # Later, once Kipps confirms:
    # def get_conversation(self, conversation_id: str) -> Conversation: ...
    # def list_conversations(self, query: ...) -> Page[Conversation]: ...
    # def mark_read(self, ...) -> None: ...
    # def place_call(self, ...) -> CallResult: ...

@dataclass
class SendResult:
    accepted: bool                 # our normalized outcome, not Kipps' field
    reference: str | None = None   # provider reference only if Kipps returns one
    upstream_status: int | None = None  # kept server-side for debugging
```

Rules:

- This interface is **our abstraction**. It does not assert that Kipps returns
  `id`, `status`, or any particular field.
- The transport adapter maps verified Kipps responses into `SendResult`.
- If Kipps returns something we did not expect, fail with `UPSTREAM_ERROR`
  rather than guessing.

## Configuration (ours)

| Env | Status | Notes |
| --- | --- | --- |
| `KIPPS_API_TOKEN` | known to exist | server-only |
| `KIPPS_API_BASE_URL` | TBD value | our config slot |
| `KIPPS_WORKSPACE_ID` | TBD if needed | one workspace |
| `KIPPS_PHONE_NUMBER_ID` | TBD if needed | sender |
| `KIPPS_API_TIMEOUT_MS` | ours | default 10s |
| `KIPPS_API_MAX_RETRIES` | ours | default 2 |

## Error handling (ours)

We will normalize failures into our own error types once we know Kipps' error
shape:

- `KippsApiError` — non-2xx response, keeps upstream status/code server-side.
- `KippsTimeoutError` — request exceeded our timeout.
- `ConfigError` — missing token/base URL.

Mapping to KFlow API responses:

| Situation | KFlow code |
| --- | --- |
| Missing config | `CONFIG_ERROR` |
| Kipps rejected the request | `UPSTREAM_ERROR` |
| Kipps timed out | `UPSTREAM_TIMEOUT` |
| Kipps rate-limited after retries | `UPSTREAM_ERROR` (surface retry hint later) |

Do not expose raw Kipps payloads to learners or the browser.

## Retry strategy (ours, pending Kipps guidance)

- Retry network errors, timeouts, and `5xx`/`429` **only**.
- Never retry validation/auth/template errors.
- Reuse the same idempotency key on every attempt.
- Keep a bounded number of attempts and a short backoff.
- Confirm Kipps' actual retry guidance before shipping.

## Testing plan

- Inject a fake transport; never call the live API in unit tests.
- Cover: success, timeout, retryable failure, non-retryable failure, unexpected
  response.
- Add real sandbox tests only after Kipps provides credentials and docs.

## How this doc evolves

1. Kipps supplies an endpoint or field.
2. Record it in [`discovery-log.md`](./discovery-log.md) with source and date.
3. Update this file with the verified request/response.
4. Implement the adapter and fake-fetch tests.
5. Remove the corresponding `TBD`.
