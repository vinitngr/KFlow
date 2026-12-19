# Tool contracts

Index of the tools Kipps can call on KFlow. The living catalog — every tool,
its inputs and access policy — is [`tools-catalog.md`](./tools-catalog.md); the
full request/response contracts live in
[`kipps/tools-api.md`](./kipps/tools-api.md).

> **Ownership:** these contracts are **ours**. Kipps calls them; we define the
> envelope, input, output, and errors. Kipps' own outbound API is separate and
> stays **TBD** — see [`kipps/discovery-log.md`](./kipps/discovery-log.md).

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/kipps/tools` | Tool manifest |
| `POST` | `/api/kipps/tools` | Execute a tool |
| `POST` | `/api/kipps/events` | Receive Kipps events (payload TBD) |
| `GET` | `/api/kipps/health` | Config/health presence |

Served by the FastAPI app in `apps/api`. Auth is defined in
[`kipps/authentication.md`](./kipps/authentication.md).

## Tools

| Tool | Purpose | Contract | Backing rule |
| --- | --- | --- | --- |
| `get_learner_context` | Find records for the conversation phone | [`tools-api.md`](./kipps/tools-api.md#get_learner_context) | Read-only phone-scoped service |
| `request_demo` | Register a demo prospect | [`tools-api.md`](./kipps/tools-api.md#request_demo) | `packages/core` (demo admission) |
| `lookup_order` | Find an order by phone/order id | [`tools-api.md`](./kipps/tools-api.md#lookup_order) | `packages/core` (order lookup) |
| `get_refund_status` | Check a refund claim | [`tools-api.md`](./kipps/tools-api.md#get_refund_status) | `packages/core` (refund state) |
| `create_refund_request` | Open a refund claim for the team | [`tools-api.md`](./kipps/tools-api.md#create_refund_request) | `packages/core` (refund policy) |
| `search_courses` | Find courses by topic/level | [`tools-api.md`](./kipps/tools-api.md#search_courses) | `packages/core` (course search) |
| `join_waitlist` | Record unmet-course demand | [`tools-api.md`](./kipps/tools-api.md#join_waitlist) | `packages/core` (demand dedupe) |
| `escalate_conversation` | Route a conversation to a person | [`tools-api.md`](./kipps/tools-api.md#escalate_conversation) | `packages/core` (routing) |
| `send_whatsapp_message` | Send text/template via Kipps | [`tools-api.md`](./kipps/tools-api.md#send_whatsapp_message) | `packages/kipps-client` (**blocked on Kipps**) |

Refund intake and phone-locked status tools are implemented in FastAPI. Other
tools in this index remain contract designs unless their implementation is
listed in the project state table.

## Adding a tool

1. Add the contract to `kipps/tools-api.md` and a row here.
2. Add the pure rule to `packages/core/` if needed.
3. Add `apps/api/routes/tools/<tool_name>.py` and register it.
4. Add tests.
5. Update the manifest and docs.

See [`development.md`](./development.md#how-to-add-a-business-tool).
