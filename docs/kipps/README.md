# Kipps integration

This folder documents the boundary between **Kipps.ai** and **KFlow**.

## The most important rule

We know **how Kipps calls us** (because we design that API). We do **not** know
Kipps' real outbound API yet. Therefore:

- ✅ **Our contracts** may define JSON: tool envelopes, tool input/output, error
  shapes, our event receiver, our auth headers.
- ❌ **Kipps' contracts** must stay **TBD**: no invented endpoint paths, request
  bodies, response fields, or error codes.

Anything on Kipps' side that is not confirmed is marked `TBD` and tracked in
[`discovery-log.md`](./discovery-log.md). Do not fill the gaps with guesses or
with WhatsApp Cloud API shapes.

## What we actually know

1. Kipps owns the WhatsApp channel and the conversational AI.
2. Kipps has its own API.
3. Kipps acts as the intermediate AI layer and calls tools when it needs a
   business action.
4. KFlow exposes a tool API for Kipps to call.
5. Kipps authenticates to KFlow with a credential passed in a header (scheme
   still to be confirmed; our server verifies it).
6. KFlow has a Kipps API token so it can call Kipps' API.
7. One organisation, one workspace. No multi-tenancy.
8. Kipps injects contact/conversation values (`phone_number`, `first_name`,
   `last_name`, `email`, `source`, `tags`) into the **agent prompt** via
   `<debug_variables>`. This is agent-instructions only; it does not populate
   API Function headers or tool arguments. The agent passes the phone explicitly
   as the `phone` tool argument.

## Two directions of traffic

### Inbound — Kipps → KFlow (our API, we own the contract)

| Method | Path | Purpose | Doc |
| --- | --- | --- | --- |
| `POST` | `/api/tools/<tool>` | Execute one tool (one route per tool) | [`../tools-catalog.md`](../tools-catalog.md) · [`tools-api.md`](./tools-api.md) |
| `GET` | `/api/tools/openapi.json` | Tools-only OpenAPI schema | [`tools-api.md`](./tools-api.md) |
| `GET` | `/api/tools/docs` | Tools Swagger UI | [`tools-api.md`](./tools-api.md) |
| `POST` | `/api/kipps/events` | Receive events (design only; Kipps delivery TBD) | [`events-api.md`](./events-api.md) |
| `GET` | `/health` | Liveness; authenticated config check at `/api/admin/health` | this file |

Auth: hashed KFlow API keys (`Authorization: Bearer <key>` or `X-API-Key:
<key>`), documented in [`authentication.md`](./authentication.md). Tool routes
verify the key before parsing business input and are phone-locked per learner.

### Outbound — KFlow → Kipps (Kipps' API)

| Capability | Endpoint | Status |
| --- | --- | --- |
| Contacts, tags, assignees, custom fields | Verified Kipps contacts API | implemented in `packages/kipps-client`; best-effort tag mirror |
| Send a message | `TBD` | waiting for Kipps API docs |
| Send a template | Verified Kipps send-template API (2026-12-21) | implemented in `packages/kipps-client` (`client.messages.send_template`); not wired into KFlow routes yet |
| Read conversations | `TBD` | waiting for Kipps API docs |
| Place a voice call | `TBD` | waiting for Kipps API docs |

We have a **Kipps API token** (`KIPPS_API_TOKEN`, server-only) and call the
verified contacts and template-send endpoints from `packages/kipps-client`.
Send text/media, conversation read, voice, and event payload shapes are **not
verified yet** and stay `TBD` in
[`discovery-log.md`](./discovery-log.md).

## What is ours vs theirs

| Thing | Owner | Status |
| --- | --- | --- |
| Tool API envelope and schemas | KFlow | defined in this folder |
| Tool auth header/HMAC scheme | KFlow server | defined; Kipps side TBD |
| Event receiver endpoint | KFlow | defined |
| Event payload shape from Kipps | Kipps | **TBD** |
| Outbound Kipps base URL/paths | Kipps | contacts + send-template verified |
| Outbound request/response JSON | Kipps | template verified; send text/media/events **TBD** |
| WhatsApp templates | Kipps/Meta | send contract verified; approval flow **TBD** |
| Voice call API | Kipps | **TBD** |

## Where the code lives

The FastAPI app serves both the dashboard admin API and the Kipps tool API.
The Next.js dashboard is UI only.

| Concern | Location | Status |
| --- | --- | --- |
| Tool routes | `apps/api/src/kflow_api/routes/tools/` | implemented (see [`../tools-catalog.md`](../tools-catalog.md)) |
| Admin API for the dashboard | `apps/api/src/kflow_api/routes/admin/` | implemented |
| Event receiver | `apps/api/src/kflow_api/routes/` | design only (Kipps payload TBD) |
| Jobs (reminders, sweeper, polling) | — | not started |
| Inbound auth, logging, errors | `apps/api/src/kflow_api/plugins/` | implemented (hashed API keys, request id, redaction) |
| Outbound Kipps client | `packages/kipps-client/` | contacts/tags + send-template SDK implemented; text/media/voice/events TBD |
| Pure business rules | `packages/core/` | implemented |
| Persistence | `packages/db/` | SQLAlchemy models + SQLite (dev migrations at boot) |
| Shared wire contracts | `packages/shared/` + API Pydantic schemas | API schemas are source of truth; minimal shared TS types |
| Dashboard | `apps/dashboard/` | working; live on most domains, some demo panels remain |

No dashboard component may call Kipps. All outbound traffic goes through
`packages/kipps-client` inside the API.

## Environment (server-only, repo-root `.env`)

See [`../../.env.example`](../../.env.example) for the complete list.

```bash
# Outbound — contacts/tags mirror (verified API)
KIPPS_API_TOKEN=
KIPPS_API_BASE_URL=https://backend.kipps.ai
KIPPS_API_TIMEOUT_MS=10000
KIPPS_API_MAX_RETRIES=2
KIPPS_CONTACT_SYNC_ENABLED=true

# Inbound — Kipps -> KFlow tools (hashed API keys in DB; env seeds first key)
KIPPS_TOOL_KEY=

# Public URLs
KFLOW_PUBLIC_URL=http://localhost:3000
KFLOW_API_PUBLIC_URL=http://localhost:8000
```

## Status

| Area | Status |
| --- | --- |
| Tool API routes | Implemented under `/api/tools/*` (courses, payments, demand, refunds, demo, learner context, team help, escalations, ping) |
| Tool auth | Implemented: hashed API keys, seeded from `KIPPS_TOOL_KEY` on first boot |
| Event receiver | Design only; payloads TBD from Kipps |
| Outbound contacts/tags mirror | Implemented with read-merge-PATCH + failure tolerance |
| Outbound send-template | Implemented in `packages/kipps-client` (not wired into KFlow routes yet) |
| Outbound send text/media, conversation, voice | TBD from Kipps — not implemented |
| Dashboard | Working against real APIs for most domains |

## Documents

- [`authentication.md`](./authentication.md) — inbound verification (ours) and
  outbound token (Kipps side TBD).
- [`tools-api.md`](./tools-api.md) — our tool API contract.
- [`../tool-contracts.md`](../tool-contracts.md) — index of the tools.
- [`../kipps-setup.md`](../kipps-setup.md) — configuring the Kipps side.
- [`sending-messages.md`](./sending-messages.md) — our send flow and internal
  endpoint; Kipps request/response TBD.
- [`client-api.md`](./client-api.md) — outbound integration status and the
  information we still need.
- [`events-api.md`](./events-api.md) — our event receiver; Kipps event shape
  TBD.
- [`discovery-log.md`](./discovery-log.md) — the only place to record verified
  Kipps behaviour.

## Information we need from Kipps

1. Base URL(s) for sandbox and production.
2. API versioning scheme.
3. Auth: token type, header format, scopes, rotation.
4. How the workspace/phone number is identified.
5. Send-message endpoint for text/media; template endpoint/fields are verified
   (see `client-api.md`).
6. Send response: id/status fields, error shape.
7. Idempotency support.
8. Conversation read/list/mark-read endpoints.
9. Event/webhook names, payloads, signature, retry policy.
10. Template management and approval flow.
11. Voice call endpoint and lifecycle events.
12. Rate limits and timeout guidance.

Record answers in [`discovery-log.md`](./discovery-log.md).
