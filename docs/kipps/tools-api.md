# KFlow tool API (Kipps → KFlow)

This is **our** API. Kipps calls it when the AI needs a business action.

> Status: the contract is implemented incrementally. Each tool section identifies
> its current route and any remaining blockers. Update this file before changing
> a tool.
>
> Only **our inbound contract** is specified here. Tools that need to call
> Kipps on the way out (`send_whatsapp_message`) cannot be implemented until
> Kipps' outbound API is confirmed; see
> [`discovery-log.md`](./discovery-log.md).

## Live endpoints

Tool routes are implemented as one endpoint per tool under `/api/tools/*`.
Each route takes that tool's input model directly as the JSON request body and
returns a typed result (`{ ok: true, ... }` with tool-specific structured
fields, or the standard error envelope). See [`../tools-catalog.md`](../tools-catalog.md) for the live route
table and OpenAPI at `GET /api/tools/openapi.json` / `GET /api/tools/docs`.
Interactive Swagger UI: <https://kflowb.orcn.dev/api/tools/docs>.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/tools/<tool route>` | Execute one tool (see catalog) |
| `GET` | `/api/tools/openapi.json` | Tools-only OpenAPI schema |
| `GET` | `/api/tools/docs` | [Tools Swagger UI](https://kflowb.orcn.dev/api/tools/docs) |

Auth: `Authorization: Bearer <kflow_live_…>` or `X-API-Key: <key>` — hashed
keys in DB, seeded once from `KIPPS_TOOL_KEY` if no key exists. See
[`authentication.md`](./authentication.md).

> **Design reference below.** The envelope/manifest examples in the rest of
> this file describe our original single-endpoint design. The live API uses the
> per-tool routes above; use the catalog + OpenAPI for current inputs.

## Execute request (original envelope design)

Preferred envelope:

```json
{
  "tool": "lookup_order",
  "callId": "call_01J...",
  "arguments": {
    "orderId": "#ORD-8821"
  }
}
```

Compatibility aliases:

- `name` is accepted instead of `tool`.
- `arguments` may be a JSON string instead of an object.
- `callId` is optional but recommended for tracing.

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `tool` | string | yes | One of the manifest names |
| `callId` | string | no | Echoed back for correlation |
| `arguments` | object \| JSON string | no | Defaults to `{}` |

Reject unknown top-level fields? No — accept and ignore them so Kipps can add
metadata, but validate `arguments` against the tool schema.

## Success response

```json
{
  "ok": true,
  "tool": "lookup_order",
  "callId": "call_01J...",
  "requestId": "req_...",
  "durationMs": 18,
  "result": {
    "summary": "Order #ORD-8821 belongs to Rohan Kulkarni for Go for Backend.",
    "data": {
      "order": { "id": "#ORD-8821" },
      "refund": null
    }
  }
}
```

- `result.summary` is safe to show to the AI / learner.
- `result.data` is structured business data.
- `requestId` is also returned in the `x-request-id` header.

## Error response

```json
{
  "ok": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Tool input did not match the schema",
    "requestId": "req_...",
    "details": [
      { "path": "input.orderId", "message": "is required" }
    ]
  }
}
```

| HTTP | Code | When |
| --- | --- | --- |
| 400 | `BAD_REQUEST` | Malformed JSON or envelope |
| 401 | `UNAUTHORIZED` | Bad/missing credentials |
| 404 | `NOT_FOUND` | Tool name or business record not found |
| 409 | `CONFLICT` | Duplicate active refund, duplicate side effect |
| 422 | `VALIDATION_ERROR` | Input failed the schema |
| 429 | `RATE_LIMITED` | Too many calls (planned) |
| 502 | `UPSTREAM_ERROR` | Kipps API call failed from a tool |
| 503 | `CONFIG_ERROR` | Required server config missing |
| 504 | `UPSTREAM_TIMEOUT` | Kipps API timeout |

## Manifest

`GET /api/kipps/tools` returns the same schema objects used for validation:

```json
{
  "ok": true,
  "version": "1",
  "tools": [
    {
      "name": "lookup_order",
      "description": "Find an order by id, email, or phone and include refund state.",
      "inputSchema": {
        "type": "object",
        "properties": {
          "orderId": { "type": "string", "description": "Order id, e.g. #ORD-8821" },
          "email": { "type": "string" },
          "phone": { "type": "string" }
        }
      }
    }
  ]
}
```

Use this endpoint to register tools in Kipps instead of copying schemas by
hand. Do not include secrets or internal policy constants in descriptions.

## Tool catalog

| Tool | Purpose | Mutates |
| --- | --- | --- |
| `get_learner_context` | Find this conversation's stored course, demo, payment, and refund records | no |
| `ping` | Connectivity + discovery probe: org the key belongs to, identity, and what Kipps sent | no |
| `lookup_order` | Find order + course progress + refund state | no |
| `get_refund_status` | Read a refund claim and its timeline | no |
| `create_refund_request` | Evaluate policy and create a claim | yes |
| `request_team_help` | Record a learner request for the team inbox | yes |
| `search_courses` | Find courses by topic/category/mode | no |
| `join_waitlist` | Add a learner to a waitlist and record demand | yes |
| `escalate_conversation` | Route a conversation to the best teammate | yes |
| `send_whatsapp_message` | Send text/template through Kipps | yes (external) |

---

## `get_learner_context`

Implemented: `POST /api/tools/get_learner_context`, API-key authenticated.
Pasteable function: `kipps-config/tools/get_learner_context.json`.

Input: required `phone` from the rendered conversation prompt; optional
`section` (`summary` default, `courses`, `demos`, `payments`, `refunds`, `all`),
`query` (rough course title/topic), `courseId` (exact owned course ID), and
`limit` (1–20, default 5). `query` and `courseId` cannot be combined.

Output (default structured JSON): `{ok, found, matches, hasMore, asOf, summary,
notes}`. Every match has `courseId`, `courseTitle`, `statusSummary`, and counts
for enrollment, demo, payment, and refund records. Detail sections return up to
five newest rows per course, with `hasMore*` flags. A true top-level `hasMore`
means the agent should narrow `query`. `notes` carries agent guardrails (for
example, do not resell, do not promise a refund). The lookup includes historical
courses. An empty response says only that no matching stored record was found
for this conversation. Pass `format: "text"` only for explicit debugging; it
returns rendered `result` text and omits `matches`.

The caller's API key authenticates Kipps; the supplied phone is not independently
verified by KFlow. The agent must use only the rendered prompt phone and send
other-number cases to `request_team_help`. No Meet/payment links, staff notes,
claim reasons, tags, or other learners' records are returned. A refund claim's
order/amount is shown only when the order is linked to this phone's contact.
Follow-up writes must perform their own ownership and eligibility checks.

## `ping`

**Live as:** `POST /api/tools/ping` (API-key guarded, but stays permissive: an
unverified key answers `authorized: false` so connectivity can be tested
before keys exist).

Diagnostic + discovery. Reports:

- `organization` — the workspace the API key belongs to, resolved from the DB
  via the key's `org_id` (never hardcoded).
- `identity` — the conversation phone and where it came from (`header`,
  development-only `query`/`body` fallback, or `none`).
- `observed` — the caller's headers (secret-bearing ones redacted) and body,
  so what Kipps sends can be verified before it is modelled.

```json
{
  "ok": true,
  "authorized": true,
  "keyName": "Kipps agent",
  "organization": { "id": 1, "name": "Default Organization" },
  "identity": { "phone": "+9198…", "source": "header" },
  "observed": { "headers": { "…": "…" }, "body": { "…": "…" } },
  "service": "kflow-api",
  "env": "development",
  "echo": "ping",
  "source": "kipps",
  "receivedAt": "2026-12-16T…"
}
```

---

## `request_team_help`

Records a learner request that needs a teammate to handle. It appears in the
Requests inbox until a signed-in teammate resolves it. Repeated calls with the
same idempotency key and payload return the original request.

**Live as:** `POST /api/tools/team_help` (KFlow tool key required).

**Input**

```json
{
  "phone": "+919876543210",
  "request": "I completed the course but cannot access my certificate.",
  "email": "learner@example.com",
  "category": "certificate",
  "idempotencyKey": "request:CH-2101:certificate"
}
```

`phone` and `request` are required and match the registered Kipps tool schema.
`email`, `category`, and `idempotencyKey` are optional. If a conversation phone
header is also present, KFlow rejects a mismatch. A matching KFlow contact
supplies the learner display name; otherwise the request appears without one.
`category` may be `email_change`, `certificate`, `payment_receipt`,
`enrollment_change`, `account_issue`, or `other`. `request` is retained as
provided, up to 600 characters. Reusing an idempotency key with changed request
data returns a conflict.

**Output**

```json
{
  "ok": true,
  "outcome": "logged",
  "requestId": "REQ-...",
  "status": "open",
  "message": "Request REQ-... is logged for team follow-up. No outcome or timeline is promised."
}
```

`outcome` is `logged`, `idempotent` (same key/payload retry), or `rejected`
(input/policy error). This tool only records a request; it does not claim that
the request has been completed or send a WhatsApp message.

---

## `lookup_order`

Find an order by id, email, or phone. Includes course progress and the latest
refund, so the AI can answer without another call.

**Input**

```json
{
  "orderId": "#ORD-8821",
  "email": "rohan.k@studioarch.in",
  "phone": "+9198..."
}
```

At least one identifier is required. If multiple orders match, return the most
recent and include `matches` (max 5) so the AI can ask which one.

**Output**

```json
{
  "summary": "Order #ORD-8821: Go for Backend, paid ₹6,499, 18% complete.",
  "data": {
    "order": {
      "id": "#ORD-8821",
      "learnerName": "Rohan Kulkarni",
      "email": "rohan.k@studioarch.in",
      "phone": "+91...",
      "courseId": "CRS-02",
      "courseTitle": "Go for Backend",
      "amount": 6499,
      "currency": "INR",
      "status": "paid",
      "purchasedAt": "2025-11-29T...",
      "progressPct": 18
    },
    "refund": null,
    "matches": []
  }
}
```

Errors: `NOT_FOUND` if nothing matches; `VALIDATION_ERROR` if no identifier.

---

## `get_refund_status`

Implemented at `POST /api/tools/refund_status`. Phone-locked status lookup.
Accepts `phone` (required) and optional `requestId`; returns structured JSON
`{ ok, outcome, message, notes, refundId, courseTitle, claim, claims }`. A
missing claim is a normal result (`ok: true`, `outcome: "not_found"`), not an
error.

Each claim object includes `refundId`, `courseTitle`, `status`, `statusLabel`,
`nextStep`, `submittedAt`, `approvedAt`, `completedAt`, `orderId`, `amount`,
`currency`, `reasonCode`, `reason`, and `decisionReason` (declined claims only).
`notes` carries agent guardrails. Proof details, internal review notes, contact
identifiers, and another conversation's claims are never included. A phone that
disagrees with the conversation identity returns `outcome: "phone_mismatch"`
rather than a 403 error envelope.

---

## `create_refund_request`

Records a learner's refund request for team review. Requests with unmatched
contacts or orders are retained for investigation; a claimed phone number is
never treated as identity verification. The result does not promise approval
or settlement. Repeated submissions are idempotent.

**Input**

```json
{
  "phone": "+919876543210",
  "refundPhone": "+919876543210",
  "courseTitle": "Network Engineering",
  "orderId": "ORD-8821",
  "reasonCode": "not_as_described",
  "reason": "The listed course module is missing.",
  "proof": "UPI reference supplied by learner",
  "idempotencyKey": "refund:request:12345"
}
```

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `phone` | string | yes | Conversation phone; must match request context |
| `refundPhone` | string | no | Purchase phone when different; requires review |
| `courseTitle` | string | one of course/order | Learner-supplied course title |
| `courseId` | string | one of course/order | Known KFlow course ID |
| `orderId` | string | one of course/order | Order reference to match against the phone |
| `reasonCode` | enum | no | `not_as_described`, `schedule_conflict`, `access_issue`, `duplicate_charge`, `financial`, `other` |
| `reason` | string | yes | Learner's explanation |
| `proof` | string | no | Transaction or proof details |
| `idempotencyKey` | string | yes | Prevents duplicate requests on retry |

Policy checks are advisory. The configured window, progress limit, high-value
gate, payment match, identity verification, and proof requirements contribute
to a score and review status. An admin may record a policy exception with a
reason; identity verification and a matching paid order remain required to
approve. Settlement is recorded only after the team verifies an external
payment; KFlow does not issue a payment itself.

**Output**

```json
{
  "ok": true,
  "outcome": "created",
  "message": "Refund request RFD-... recorded — Network Engineering.",
  "refundId": "RFD-...",
  "courseTitle": "Network Engineering",
  "claim": {
    "refundId": "RFD-...",
    "courseTitle": "Network Engineering",
    "status": "MANUAL_REVIEW",
    "statusLabel": "in review",
    "nextStep": "The team is reviewing your request.",
    "submittedAt": "2026-12-22T10:22:00",
    "orderId": null,
    "amount": null,
    "currency": "INR",
    "reasonCode": "not_as_described",
    "reason": "A listed module is missing",
    "decisionReason": null
  },
  "claims": [],
  "notes": [
    "Request recorded for human review — do not promise approval, an amount, or a settlement date.",
    "No automatic WhatsApp confirmation was sent."
  ]
}
```

`outcome` distinguishes a new claim (`created`), an existing claim in this
conversation (`existing`), a claim that belongs to a different conversation
(`foreign_claim`; ownership verification required, no details leaked), and
expected input outcomes (`missing_reference`, `phone_mismatch`, `conflict`).
Business outcomes return `{ ok: true, outcome, message, notes }` with a clear
reason and next step instead of treating the business outcome as a tool
failure.

---

## `search_courses`

**Input**

```json
{
  "query": "kubernetes",
  "category": "Tech",
  "mode": "Online",
  "level": "Intermediate"
}
```

All fields optional. `query` matches title, description, tags, category, and
level. `mode` is a hard filter when passed; `level` and `category` are soft
ranking hints. Only Live courses are returned, up to 5.

**Output**

```json
{
  "ok": true,
  "courses": [
    {
      "id": "CRS-02",
      "title": "Go for Backend",
      "mode": "Online",
      "level": "Intermediate",
      "price": 6499,
      "currency": "INR",
      "durationWeeks": 8,
      "seatsLeft": 28,
      "seatsTotal": 30,
      "nextBatchStart": "2026-12-15",
      "demoAvailable": false,
      "description": "Hands-on backend cohort."
    }
  ],
  "message": null
}
```

Structured JSON with up to 5 live courses. If nothing matches, `courses` is
empty and `message` explains that no match was found and suggests the waitlist;
no demand is created here — use `join_waitlist`.

---

## `get_course`

**Input**

```json
{
  "courseId": "CRS-02",
  "section": "overview"
}
```

`section` is `overview` (default), `batches`, `syllabus`, `demo`, or `all`.
Only Live courses are available; draft/internal courses return `NOT_FOUND`.

**Output**

```json
{
  "ok": true,
  "courseId": "CRS-02",
  "title": "Go for Backend",
  "section": "overview",
  "overview": {
    "id": "CRS-02",
    "title": "Go for Backend",
    "mode": "Online",
    "level": "Intermediate",
    "price": 6499,
    "currency": "INR",
    "durationWeeks": 8,
    "seatsLeft": 28,
    "seatsTotal": 30,
    "nextBatchStart": "2026-12-15",
    "demoAvailable": false,
    "description": "Hands-on backend cohort."
  },
  "batches": null,
  "nextBatchStart": "2026-12-15",
  "syllabus": null,
  "demo": null
}
```

Structured JSON for the requested section only. The `batches` section includes
each batch `id`, `name`, `status`, `capacity`, `enrolled`, `seatsLeft`, dates,
`days`, `startTime`, `durationMinutes`, and `timezone` so the agent can pass the
selected `batchId` to `enroll_learner`; use `get_batch` for a specific batch's
holidays and gated Meet access. `syllabus` returns module `order`, `title`, and
`summary`; `demo` returns `enabled`, `capacity`, `seatsLeft`, and `nextSession`.
Files, learner data, other internal fields, and Meet URLs are never returned.

---

## `get_batch`

Read one batch and, with the conversation phone, verify class access.

**Input**

```json
{
  "batchId": "CRS-02-B1",
  "phone": "+9198...",
  "section": "overview"
}
```

`batchId` is required. `section` is `overview` (default), `schedule`,
`holidays`, `seats`, `access`, or `all`. `phone` is optional for public
sections and required for `access`; if an identity header is also present it
must match. Only Live courses are available; unknown/draft batches return
`NOT_FOUND`.

**Output (public)**

```json
{
  "ok": true,
  "batchId": "CRS-02-B1",
  "batchName": "Evening Cohort",
  "status": "enrolling",
  "courseId": "CRS-02",
  "courseTitle": "Go for Backend",
  "mentor": null,
  "section": "overview",
  "schedule": {
    "days": [1, 3, 5],
    "startTime": "19:30",
    "durationMinutes": 75,
    "timezone": "Asia/Kolkata",
    "startDate": "2026-12-15",
    "endDate": "2027-01-26",
    "nextSession": "2026-12-17"
  },
  "seats": { "capacity": 30, "enrolled": 2, "seatsLeft": 28 },
  "holidays": null,
  "nextSession": "2026-12-17",
  "access": null,
  "note": null
}
```

Public sections return batch name/status/IDs, timing, dates, holidays, seats,
and next session when known. They never include the Meet URL.

**Output (`access`)**

```json
{
  "ok": true,
  "batchId": "CRS-02-B1",
  "batchName": "Evening Cohort",
  "status": "enrolling",
  "courseId": "CRS-02",
  "courseTitle": "Go for Backend",
  "section": "access",
  "schedule": { "days": [1, 3, 5], "startTime": "19:30", "durationMinutes": 75 },
  "access": {
    "allowed": true,
    "reason": "Class access allowed for Evening Cohort (Go for Backend).",
    "meetUrl": "https://meet.google.com/..."
  }
}
```

The Meet URL is returned only inside `access.meetUrl` for `section="access"`,
and only when `access.allowed` is true: the conversation phone has an active
enrollment in that exact batch and workspace policy allows class access (paid
order, or `allowClassAccessWithoutPayment` for pending). Missing enrollment,
blocked pending payment, or a missing configured link returns `allowed: false`
with a readable `reason` and `meetUrl: null`. `all` lists only public sections
and adds a `note` directing the agent to call `access` with the phone.

---

## `join_waitlist`

Records/increments demand for a missing topic. Keeps one entry per learner
(phone) + matched topic; repeated asks from the same learner (including new
sessions) increment `askCount` instead of creating duplicates or rejecting.
Uses the conversation phone automatically — never asks the learner for it.

**Input**

```json
{
  "phone": "+9195...",
  "topic": "Kubernetes for developers",
  "preferredMode": "Online",
  "interestLevel": "high",
  "conversationId": "CH-2105"
}
```

`phone` is the prompt's `phone_number`; optional follow-ups
(`preferredMode`, `level`, `budgetMin`, `budgetMax`, `notes`) and
`interestLevel` (`casual` | `warm` | `high`) are only passed when the learner
actually stated/signalled them.

**Output**

```json
{
  "summary": "Noted — saved \"Kubernetes for developers\" again (asked 2 times).",
  "action": "updated",
  "demandId": "DM-01",
  "topic": "Kubernetes for developers",
  "status": "detected",
  "asks": 24,
  "askCount": 2,
  "interestLevel": "high",
  "waitlistCount": 18,
  "addedToWaitlist": true,
  "matchedCourse": null
}
```

`asks` is total asks across all learners for the topic; `askCount` is this
learner's frequency. `action` is `created`, `merged`, `updated`, or
`matched_course`. When a live course matches, no demand is written and
`matchedCourse` identifies it.

---

## `escalate_conversation`

Implemented at `POST /api/tools/escalate_conversation`. Routes a conversation
to an available teammate using matching tags, open load (escalations in
`assigned` or `picked_up`), pending assignment capacity, and rating. The
selected teammate gets a live KFlow notification and, when enabled, an email
with two personal signed links: **Open chat & claim** (assigns the chat to
the recipient, clears their inbox notification for it, then redirects to the
configured Kipps inbox chat) and **Mark resolved** (closes the escalation,
clears the notification, and shows a confirmation page). Links expire after
`KFLOW_EMAIL_LINK_TTL_HOURS` (default 72h) and need no KFlow login. A teammate
can still claim and resolve from the notification instead; resolving releases
their load. Email is sent per recipient so each link is bound to its
recipient. Members who are away (`available: false`) or at capacity are
skipped. No Kipps outbound call is made.

**Input**

```json
{
  "phone": "+919876543210",
  "idempotencyKey": "handoff:chat-2101",
  "tags": ["Refund", "Course support"],
  "priority": "high",
  "summary": "Learner wants a full refund; gRPC module is missing.",
  "learnerName": "Rohan Kulkarni"
}
```

`phone` is the conversation phone from the rendered prompt. `tags` is optional;
`priority` defaults to `normal`. Use one stable idempotency key per handoff.

**Output**

```json
{
  "ok": true,
  "outcome": "assigned",
  "message": "Escalation esc-... created and assigned to Aarti. They'll pick up the chat shortly.",
  "escalationId": "esc-...",
  "status": "assigned",
  "assignedTo": "Aarti",
  "phone": "+919876543210"
}
```

`outcome` is `assigned`, `unassigned`, or `rejected` (with `ok: false`).
When nobody is eligible (everyone away, at capacity, or no tag match), the
escalation is still recorded as `unassigned` and every active owner/admin is
alerted, tagged or not. `idempotencyKey` is required;
retries with the same key reuse the escalation and never send another email.
Email delivery defaults on. The workspace escalation settings control email
and dashboard sound. A console email provider logs the mail but cannot deliver
it; the notification still appears.

---

## `send_whatsapp_message`

**Blocked on Kipps.** This tool exists so a KFlow tool or admin action can
trigger an outbound message without duplicating the Kipps client. The request
and response shown here are **our tool contract**; the actual Kipps call is
`TBD`.

Prefer templates for business-initiated messages. Confirm how Kipps enforces
this before shipping.

**Text input**

```json
{
  "to": "+9198...",
  "kind": "text",
  "text": "Hi Rohan, your refund is approved and processing.",
  "conversationId": "CH-2101",
  "idempotencyKey": "msg:RFD-1042:approved"
}
```

**Template input**

```json
{
  "to": "+9198...",
  "kind": "template",
  "template": "refund_status_update",
  "language": "en",
  "variables": ["Rohan", "RFD-1042"],
  "idempotencyKey": "msg:RFD-1042:processing"
}
```

**Output (our normalized result)**

```json
{
  "summary": "Message accepted by KFlow for delivery.",
  "data": {
    "accepted": true,
    "reference": "provider-reference-if-any",
    "conversationId": "CH-2101"
  }
}
```

`accepted` means KFlow accepted the request, not that Kipps delivered it.
Delivery status depends on Kipps' event contract (TBD).

Errors: `CONFIG_ERROR` if required Kipps config is missing; `UPSTREAM_ERROR` /
`UPSTREAM_TIMEOUT` from Kipps once the adapter exists. See
[`sending-messages.md`](./sending-messages.md).

---

## Cross-cutting behaviour

### Learner identity

Kipps injects the conversation phone into the **agent prompt** (`phone_number`;
see [`../../kipps-config/prompt-variables.md`](../../kipps-config/prompt-variables.md)).
The agent sends it as the `phone` tool argument on phone-locked tools. Kipps
does not interpolate API Function headers or auto-fill tool arguments, so the
value must be explicit. KFlow also accepts `X-Phone-Number` when present; if
both are sent and disagree, the request is rejected.

### Idempotency

- `create_refund_request`: idempotent per order + active claim.
- `join_waitlist`: one entry per learner + matched topic; repeat asks increment `askCount`.
- `send_whatsapp_message`: use `idempotencyKey`. We will pass it to Kipps;
  whether Kipps honors it is **TBD**.
- `escalate_conversation`: retries reuse the required `idempotencyKey`.

### Timeouts and retries

- Kipps should time out tool calls after ~15s and retry only on `5xx`/timeout.
- Retries must reuse the same `callId` and `idempotencyKey` when present.
- KFlow should return quickly; slow upstream sends belong in a queue later.

### Rate limits

Planned: per workspace, and per tool for expensive operations. Return `429`
with `Retry-After`. Not implemented yet.

### Versioning

`/api/kipps/tools` is v1. Breaking changes get `/api/kipps/tools/v2`; additive
fields are safe.

### Human approval

`create_refund_request` never settles money. It creates a claim for the team.
Above the high-value gate, a person must approve. No tool should move money
directly.

## request_demo

Implemented: `POST /api/tools/request_demo`, API-key authenticated. The pasteable
function is `kipps-config/tools/request_demo.json`.

Input: required `name` (1–120), `phone` (5–40), `email` (valid email, up to 320),
`courseId` (1–36); optional `batchId` (1–36), `note` (up to 300).
Phone comes from the conversation prompt; a supplied identity header must agree.
The course must be live and demo-enabled; the batch must belong to that course.

Returns structured JSON:
`{ ok, outcome, courseId, courseTitle, status, demoSession, meetUrl, message }`.
`outcome` is one of `approved`, `pending`, `waitlisted`, `rejected`,
`unavailable`, `allowance_exhausted`, `full`, or `status`; `message` explains
the status and next step. Expected refusals (demo disabled, allowance used,
full with waitlist closed) return `ok: true` with their outcome and message
rather than an error envelope. A Meet URL is returned only for approved joiners
when `demoPolicy.sendJoinLink` is enabled; otherwise `meetUrl` is `null`. This
call does not send an email or WhatsApp message.

Creates/reuses a contact and demo joiner without tags, activity events, orders,
or paid enrollment. Normalized phone + course is the natural idempotency key:
retries reuse the existing registration, including rejected requests, and do not
change its email or batch. Corrections and repeat sessions need team assistance.
Pending requests reserve available capacity; approved and pending
requests count toward the cap. Capacity 0 means unlimited. Full demos waitlist
only when `waitlistWhenFull` is enabled; otherwise the result says the demo is
full and the waitlist is closed. `autoApprove` controls immediate approval.
Attended history across matching phone records enforces the course allowance
(0 means unlimited); an exhausted allowance returns an `allowance_exhausted`
outcome with a `message` so the agent can explain it and offer the team.

Errors are reserved for call problems: missing/invalid key (401), invalid
fields (422), invalid/mismatched phone (400), missing/non-live course or
wrong-course batch (404). No Meet link appears in errors.
