# Tools catalog (living file)

One page that lists **every tool Kipps can call on KFlow**, what it takes, and
who may call it. Full request/response contracts and examples live in
[`kipps/tools-api.md`](./kipps/tools-api.md); agent-facing function JSON lives
in [`../kipps-config/tools/`](../kipps-config/tools/).

> **Ownership reminder:** tool contracts are **ours** (envelope, input, output,
> errors). Kipps' own outbound API is separate and stays **TBD** until verified
> — see [`kipps/discovery-log.md`](./kipps/discovery-log.md).

## Access policy

- **Auth:** every `/api/tools/*` call must carry a KFlow API key
  (`Authorization: Bearer <key>` or `X-API-Key: <key>`), verified before any
  business input is parsed. No key → 401, always. Keys are stored hashed; create
  them in Settings → Integrations (or seed the first one with `KIPPS_TOOL_KEY`).
- **Read tools are phone-locked.** Learner-info tools only return data for the
  phone number of the conversation in progress. The agent can never enumerate
  people, browse other learners, or query by email/name.
- **The WhatsApp phone number is the identity.** No OTP in v1; the channel
  already binds the number. Kipps injects it into the **agent prompt**
  (`phone_number`); the agent passes it as the `phone` tool argument. Kipps does
  not interpolate API Function headers or auto-fill tool arguments. KFlow still
  honours `X-Phone-Number` when present and rejects a header/argument mismatch.
  In development a `?phone=` query param or body `phone` is accepted as a
  fallback. Never ask for the number when the prompt already provides it.
- **Money is never confirmed by chat.** Payment tools report gateway-webhook
  truth or nothing ("not visible yet").
- **Human-only actions stay human:** approving a refund, approving a demo
  joiner beyond the cap, marking attendance, broadcasts.
- **Idempotency:** write tools accept an idempotency key so WhatsApp retries
  never duplicate enrollments, demos, orders, or team requests.

OpenAPI: `GET /api/tools/openapi.json` · Swagger UI:
<https://kflowb.orcn.dev/api/tools/docs> (`GET /api/tools/docs`).
Full API docs: `GET /api/docs`.

---

## ✅ Implemented (`POST /api/tools/*`)

| Tool (operation) | Route | Input | Behavior / returns |
| --- | --- | --- | --- |
| `ping` (`tool_ping`) | `/ping` | optional `{ message, source }` + any extra fields | Verifies key, echoes redacted headers/body and conversation identity; discovery probe |
| `search_courses` (`tool_search_courses`) | `/courses/search` | `{ query?, mode?, level?, category? }` | Structured JSON for up to 5 live courses (`id`, `title`, `mode`, `level`, `price`, `durationWeeks`, seats, `nextBatchStart`, `demoAvailable`, `description`); `message` when empty |
| `get_course` (`tool_get_course`) | `/courses/get` | `{ courseId, section? }` | Structured JSON for one section (`overview` / `batches` / `syllabus` / `demo` / `all`); never returns files, learner data, or Meet URLs |
| `get_batch` | `/batch` | `{ batchId, phone?, section? }` | Structured JSON: public batch schedule/holidays/seats; `section="access"` returns `access.meetUrl` only when phone has active enrollment in that batch and access policy allows it |
| `get_learner_context` | `/get_learner_context` | `{ phone? }` (phone-locked) | Structured JSON phone-scoped learner context across courses/enrollments/payments/refunds; default `format="json"` (`format="text"` opt-in) |
| `request_demo` | `/request_demo` | name, phone, email, courseId, batchId?, note? | Idempotent demo registration; structured JSON with `outcome`, `status`, `demoSession`, `meetUrl`, `message` (expected refusals as ok outcome) |
| `enroll_learner` | `/enroll_learner` | name, phone?, email, courseId, batchId?, idempotencyKey? | Single enrollment write: new learner creates order + link; existing unpaid registration reuses/refreshes the link; already-paid returns `already_enrolled` with payment confirmed |
| `create_order` | `/create_order` | phone?, courseId, batchId?, idempotencyKey? | Legacy server-only compatibility route — do not expose to Kipps; `enroll_learner` covers it |
| `check_payment_status` | `/check_payment_status` | phone?, courseId or orderId | Phone-locked order status (`pending`/`paid`/`failed`/`cancelled`), paid amount, expiry, summary; webhook truth only |
| `regenerate_payment_link` | `/regenerate_payment_link` | phone?, courseId or orderId | Optional server-only helper for a fresh link; not exposed to Kipps — `enroll_learner` already refreshes pending/failed links within policy |
| `join_waitlist` (`tool_join_waitlist`) | `/waitlist` | topic, phone?, preferredMode?, level?, budgetMax?, notes?, interestLevel? | Merges matching demand topic, one entry per learner+topic, bumps ask count, applies wishlist tag; call only when no live course matches |
| `create_refund_request` | `/create_refund_request` | phone?, orderId/courseId, reason, details?, idempotencyKey? | Structured JSON (`outcome`, `message`, `claim`, `notes`); opens a refund claim for human review; policy checks (window, progress, amount gate) |
| `get_refund_status` | `/refund_status` | phone, requestId? | Structured JSON phone-locked refund claim status (`outcome`, `claims`, `notes`) + next step |
| `request_team_help` | `/team_help` | phone, request, email?, category?, idempotencyKey? | Structured JSON (`outcome`, `requestId`, `status`, `message`); retries with same key/payload do not duplicate |
| `escalate_conversation` | `/escalate_conversation` | phone, summary, tags/priority, idempotencyKey? | Structured JSON (`outcome`, `message`, `escalationId`, `status`, `assignedTo`); routes to the best available teammate; creates notification + signed email action links |
| `report_internal_issue` | `/report_issue` | issue, category, severity?, courseId?, batchId?, phone? | Structured JSON (`outcome`, `reference`, `message`); records an internal issue in the team activity feed with a reference; continue helping the learner |

## 🚧 Contract designed, not implemented

| Tool | Status / reason |
| --- | --- |
| `lookup_order` | Covered in practice by `check_payment_status` / `get_learner_context`; contract-only in docs |
| `get_learner_status` / `check_demo_history` | Superseded by `get_learner_context`; contract-only |
| `send_whatsapp_message` | 🚫 Blocked on Kipps' verified outbound send API — do not invent |

## Out of scope for tools (by design)

- Rejecting unknown Meet joiners → Google Meet's waiting room.
- Marking attendance → human (or a future verified Google Meet API import).
- Broadcast/nudge sending → needs Kipps outbound (🚫 TBD).
- Approving refunds or over-cap demos → human-only in the dashboard.

## Adding a new tool

1. Add a section here with input/behavior/policy.
2. Write the full contract in `kipps/tools-api.md` before implementing.
3. Implement in `apps/api/routes/tools/<tool_name>.py`, pure rules in
   `packages/core/`, tests in `apps/api/tests/`.
4. Add the agent-facing function JSON in `kipps-config/tools/`.
5. Move it to ✅ in this file.
