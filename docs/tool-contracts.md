# Tool contracts

Index of the tools Kipps can call on KFlow. The living catalog — every tool,
its inputs and access policy — is [`tools-catalog.md`](./tools-catalog.md); the
full request/response contracts live in
[`kipps/tools-api.md`](./kipps/tools-api.md).

> **Ownership:** these contracts are **ours**. Kipps calls them; we define the
> envelope, input, output, and errors. Kipps' own outbound API is separate and
> stays **TBD** — see [`kipps/discovery-log.md`](./kipps/discovery-log.md).

## Endpoints

Live tool routes are served by FastAPI under `/api/tools/*` (one route per
tool). See [`tools-catalog.md`](./tools-catalog.md) for the route table and
[`diagrams/tool-call-flow.md`](./diagrams/tool-call-flow.md) for the request
flow.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/tools/<tool>` | Execute one tool (API key required) |
| `GET` | `/api/tools/openapi.json` | Tools-only OpenAPI schema |
| `GET` | `/api/tools/docs` | Tools Swagger UI |
| `GET` | `/health` | Liveness (`/api/admin/health` is the authenticated health check) |

Auth is defined in [`kipps/authentication.md`](./kipps/authentication.md):
`Authorization: Bearer <api key>` or `X-API-Key: <api key>`. The legacy design
path `/api/kipps/tools` is not exposed; use the live routes above.

> **Events:** `POST /api/kipps/events` is still a design contract; the receiver
> is not wired because Kipps' event payload shape is **TBD**.

## Tools

| Tool | Route | Contract | Backing rule |
| --- | --- | --- | --- |
| `ping` | `/api/tools/ping` | [tools-api.md](./kipps/tools-api.md) | Connectivity + discovery |
| `search_courses` | `/api/tools/courses/search` | [tools-api.md](./kipps/tools-api.md#search_courses) | `packages/core` course search |
| `get_course` | `/api/tools/courses/get` | [tools-api.md](./kipps/tools-api.md#get_course) | Live-course serializer |
| `get_batch` | `/api/tools/batch` | [tools-api.md](./kipps/tools-api.md#get_batch) | Batch details + phone-gated class access |
| `get_learner_context` | `/api/tools/get_learner_context` | [tools-api.md](./kipps/tools-api.md#get_learner_context) | Phone-scoped read service |
| `request_demo` | `/api/tools/request_demo` | [tools-api.md](./kipps/tools-api.md#request_demo) | `packages/core` demo admission |
| `enroll_learner` | `/api/tools/enroll_learner` | [tools-api.md](./kipps/tools-api.md) | `packages/core` enrollment + payments |
| `create_order` | `/api/tools/create_order` | legacy server-only alias — not exposed to Kipps; use `enroll_learner` | `packages/core` order rules |
| `check_payment_status` | `/api/tools/check_payment_status` | [tools-api.md](./kipps/tools-api.md) | Order state + webhook truth |
| `regenerate_payment_link` | `/api/tools/regenerate_payment_link` | [tools-api.md](./kipps/tools-api.md) | Gateway + regeneration policy |
| `join_waitlist` | `/api/tools/waitlist` | [tools-api.md](./kipps/tools-api.md#join_waitlist) | `packages/core` demand dedupe |
| `create_refund_request` | `/api/tools/create_refund_request` | [tools-api.md](./kipps/tools-api.md#create_refund_request) | `packages/core` refund policy |
| `get_refund_status` | `/api/tools/refund_status` | [tools-api.md](./kipps/tools-api.md#get_refund_status) | Refund state machine |
| `request_team_help` | `/api/tools/team_help` | [tools-api.md](./kipps/tools-api.md) | Team request service |
| `escalate_conversation` | `/api/tools/escalate_conversation` | [tools-api.md](./kipps/tools-api.md#escalate_conversation) | `packages/core` routing |
| `send_whatsapp_message` | — | [tools-api.md](./kipps/tools-api.md#send_whatsapp_message) | **Blocked on Kipps outbound** |

## Adding a tool

1. Add the contract to `kipps/tools-api.md` and a row here + in
   `tools-catalog.md`.
2. Add the pure rule to `packages/core/` if needed.
3. Add `apps/api/routes/tools/<tool_name>.py` and register it.
4. Add tests + agent-facing JSON in `kipps-config/tools/`.
5. Update the manifest and docs.

See [`development.md`](./development.md#how-to-add-a-business-tool).
