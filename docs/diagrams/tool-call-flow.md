# Tool call flow (Kipps → KFlow)

Kipps calls KFlow when the conversational AI needs a real business action.

```mermaid
sequenceDiagram
  autonumber
  participant U as Learner (WhatsApp)
  participant K as Kipps.ai agent
  participant A as KFlow API (`/api/tools/*`)
  participant S as Service + packages/core
  participant D as packages/db (SQLite)

  U->>K: "Can you refund my course?"
  K->>K: Read agent prompt (`phone_number`, `name`, `email`)
  K->>A: POST /api/tools/create_refund_request<br/>Authorization: Bearer <KFlow API key><br/>{ phone, courseId, reason, idempotencyKey }
  A->>A: Verify API key (hash lookup) + tool identity
  A->>A: Validate Pydantic input
  A->>S: create_tool_refund(...)
  S->>S: Apply refund policy (window, progress, amount gate)
  S->>D: Lookup order + contact, insert refund request
  D-->>S: row persisted
  S-->>A: typed result model
  A-->>K: 200 { ok: true, result: { summary, data } }
  K-->>U: "I've raised the request — the team will review it."
```

## Error path

Errors use the standard envelope with a `requestId`; an invalid or missing API
key fails with **401 before the body is parsed as business input**.

```json
{
  "ok": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Tool input did not match the schema",
    "requestId": "req_...",
    "details": [{ "path": "body.courseId", "message": "is required" }]
  }
}
```

## Live tool endpoints

| Tool (operation) | Route | Notes |
| --- | --- | --- |
| `tool_ping` | `POST /api/tools/ping` | Connectivity + header/body discovery |
| `tool_search_courses` | `POST /api/tools/courses/search` | Read-only, live courses only |
| `tool_get_course` | `POST /api/tools/courses/get` | One compact section; no learner data |
| `enroll_learner` | `POST /api/tools/enroll_learner` | Idempotent; creates order + payment link |
| `create_order` | `POST /api/tools/create_order` | Existing learner, new/reused order |
| `check_payment_status` | `POST /api/tools/check_payment_status` | Phone-locked, webhook truth only |
| `regenerate_payment_link` | `POST /api/tools/regenerate_payment_link` | Subject to workspace policy |
| `tool_join_waitlist` | `POST /api/tools/waitlist` | Demand dedupe + wishlist tag |
| `create_refund_request` | `POST /api/tools/create_refund_request` | Intake only; human approves |
| `get_refund_status` | `POST /api/tools/refund_status` | Phone-locked |
| `request_team_help` | `POST /api/tools/team_help` | Durable team request inbox |
| `request_demo` | `POST /api/tools/request_demo` | Idempotent demo registration |
| `get_learner_context` | `POST /api/tools/get_learner_context` | Phone-scoped learner context |
| `escalate_conversation` | `POST /api/tools/escalate_conversation` | Routes to best available teammate |

OpenAPI: `GET /api/docs` (full API), `GET /api/tools/docs` (tools only).
See [`../tools-catalog.md`](../tools-catalog.md) for inputs and policy.

## Phone-lock rule

The learner's WhatsApp number is the identity. Kipps renders `phone_number`
into the agent prompt; the agent passes it as the `phone` tool argument.
KFlow also honours `X-Phone-Number` when present and rejects mismatches. A
tool can never be used to enumerate other learners.
