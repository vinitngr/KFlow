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
| `GET` | `/api/kipps/tools` | Tool manifest | [`tools-api.md`](./tools-api.md) |
| `POST` | `/api/kipps/tools` | Execute a tool | [`tools-api.md`](./tools-api.md) |
| `POST` | `/api/kipps/events` | Receive events (planned; Kipps delivery TBD) | [`events-api.md`](./events-api.md) |
| `GET` | `/api/kipps/health` | Health/config presence | this file |

Auth: our header/signature scheme, documented in
[`authentication.md`](./authentication.md). The exact credential Kipps will
send is a joint decision; the server side is ours.

### Outbound — KFlow → Kipps (Kipps' API, not yet known)

| Capability | Endpoint | Status |
| --- | --- | --- |
| Send a message | `TBD` | waiting for Kipps API docs |
| Send a template | `TBD` | waiting for Kipps API docs |
| Read conversations | `TBD` | waiting for Kipps API docs |
| Place a voice call | `TBD` | waiting for Kipps API docs |

What we know for sure: we have a **Kipps API token** and will call Kipps from
the server. The base URL, paths, auth header, payloads, responses, and error
codes are **not documented yet**. See [`client-api.md`](./client-api.md) for the
information we need and the internal interface we will implement once known.

## What is ours vs theirs

| Thing | Owner | Status |
| --- | --- | --- |
| Tool API envelope and schemas | KFlow | defined in this folder |
| Tool auth header/HMAC scheme | KFlow server | defined; Kipps side TBD |
| Event receiver endpoint | KFlow | defined |
| Event payload shape from Kipps | Kipps | **TBD** |
| Outbound Kipps base URL/paths | Kipps | **TBD** |
| Outbound request/response JSON | Kipps | **TBD** |
| WhatsApp templates | Kipps/Meta | **TBD** |
| Voice call API | Kipps | **TBD** |

## Where the code lives

The public HTTP paths (`/api/kipps/...`) are unchanged. They are served by the
FastAPI app, not the Next.js dashboard.

| Concern | Location | Status |
| --- | --- | --- |
| Tool routes + manifest | `apps/api/routes/tools/` | planned, not built |
| Admin API for the dashboard | `apps/api/routes/admin/` | planned, not built |
| Event receiver | `apps/api/routes/` (file TBD) | planned, not built |
| Jobs (reminders, sweeper, polling) | `apps/api/jobs/` | planned, not built |
| Inbound auth, logging, errors | `apps/api/plugins/` | planned, not built |
| Outbound Kipps client | `packages/kipps-client/` | not built; Kipps API TBD |
| Pure business rules | `packages/core/` | planned, not built |
| Persistence | `packages/db/` | planned; DB tooling TBD |
| Shared wire contracts | `packages/shared/` | planned; schema strategy TBD |
| Dashboard | `apps/dashboard/` | working demo, UI only |

No dashboard component may call Kipps. All outbound traffic goes through
`packages/kipps-client` inside the API.

## Environment (planned)

Server-only. Values marked TBD depend on Kipps' docs.

```bash
# Outbound — we have a token; exact usage TBD
KIPPS_API_TOKEN=...
KIPPS_API_BASE_URL=            # TBD: Kipps base URL
KIPPS_WORKSPACE_ID=            # if Kipps requires it
KIPPS_PHONE_NUMBER_ID=         # if Kipps requires it

# Inbound — ours
KIPPS_TOOL_KEY=...             # Kipps -> KFlow tool calls
KIPPS_WEBHOOK_SECRET=...       # Kipps -> KFlow events

# Client behaviour (ours)
KIPPS_API_TIMEOUT_MS=10000
KIPPS_API_MAX_RETRIES=2
KIPPS_ALLOW_INSECURE_DEV_AUTH=false
KFLOW_PUBLIC_URL=http://localhost:3000
```

## Status

| Area | Status |
| --- | --- |
| Tool API contract | Designed (our side) |
| Tool auth | Designed (our side) |
| Event receiver | Designed (our side) |
| Event payloads | TBD from Kipps |
| Outbound client | Not started; waiting for Kipps API |
| Sending messages | Our flow designed; Kipps call TBD |
| Voice | TBD from Kipps |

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
5. Send-message endpoint: method, path, text payload, template payload, media.
6. Send response: id/status fields, error shape.
7. Idempotency support.
8. Conversation read/list/mark-read endpoints.
9. Event/webhook names, payloads, signature, retry policy.
10. Template management and approval flow.
11. Voice call endpoint and lifecycle events.
12. Rate limits and timeout guidance.

Record answers in [`discovery-log.md`](./discovery-log.md).
