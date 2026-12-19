# Tools catalog (living file)

One page that lists **every tool Kipps can call on KFlow**, what it takes, and
who may call it. As we grow, this file grows — add new tools here first, then
write the full contract in [`kipps/tools-api.md`](./kipps/tools-api.md) when the
tool is ready to implement.

> **Ownership reminder:** tool contracts are **ours** (envelope, input, output,
> errors). Kipps' own outbound API is separate and stays **TBD** until verified
> — see [`kipps/discovery-log.md`](./kipps/discovery-log.md).

## Access policy

- **Auth:** every `/api/tools/*` call must carry the Kipps API key, verified
  before any business input is parsed. No key → 401, always.
- **Read tools are phone-locked.** Learner-info tools only return data for the
  phone number of the conversation in progress. The agent can never enumerate
  people, browse other learners, or query by email/name.
- **The WhatsApp phone number is the identity.** No OTP in v1; the channel
  already binds the number. Kipps injects it into the **agent prompt**
  (`phone_number`); the agent passes it as the `phone` tool argument. Kipps does
  not interpolate API Function headers or auto-fill tool arguments. KFlow still
  honours `X-Phone-Number` when present and rejects a header/argument mismatch.
  Never ask for the number when the prompt already provides it. Write tools
  still validate server-side. See
  [`../kipps-config/prompt-variables.md`](../kipps-config/prompt-variables.md).
- **Money is never confirmed by chat.** Payment tools report gateway-webhook
  truth or nothing ("not visible yet").
- **Human-only actions stay human:** approving a refund, approving a demo
  joiner beyond the cap, marking attendance, broadcasts.
- **Idempotency:** write tools accept an idempotency key so WhatsApp retries
  never duplicate enrollments, demos, or orders.

## Status legend

✅ implemented · 📋 designed (contract in tools-api.md) · 🧭 planned (shape agreed here, contract to be written) · 🚫 blocked on Kipps' verified outbound API

---

## ✅ Implemented

### `ping` — connectivity + discovery probe
- **Input:** optional `{ message, source }`. Any other JSON fields are echoed back untouched.
- **Returns:** whether the API key verified, the organization the key belongs to (resolved from the DB via the key's `org_id` — never a hardcoded org), the conversation identity (phone + where it came from: header / dev query param / dev body field), and the redacted headers + body the caller actually sent.
- **Live as:** `POST /api/tools/ping`.
- **Discovery note:** use this to learn what Kipps actually includes on tool calls (custom headers, the learner-phone header name and value). Every finding gets verified in [`kipps/discovery-log.md`](./kipps/discovery-log.md) before it is modelled anywhere.

### `search_courses` — course discovery
- **Input:** optional `{ query, mode, level, category }`. `mode` is a hard filter; `level` and `category` are soft ranking hints.
- **Returns:** compact plain text for up to 5 live courses: course ID, title, mode, level, price, duration, seats left/total, next batch start, and short description (plus a free-demo line when enabled).
- **Live as:** `POST /api/tools/courses/search`.

### `get_course` — course detail
- **Input:** `{ courseId, section? }` where `section` is `overview` (default), `batches`, `syllabus`, `demo`, or `all`.
- **Returns:** compact plain text for the requested section only. The batches section includes batch IDs for `enroll_learner`; omits files, learner data, and Meet URLs.
- **Live as:** `POST /api/tools/courses/get`.

### `enroll_learner` — enroll + payment link
- **Input:** `name`, `phone?` (conversation phone from the agent prompt; `X-Phone-Number` still honoured when present), `email` (required for Google Meet), `courseId`, `batchId?`, `idempotencyKey?`.
- **Behavior:** find-or-create the contact by phone, enforce the workspace enrollment policy, create (or reuse) the pending order + Razorpay payment link. Never duplicates on retries.
- **Live as:** `POST /api/tools/enroll_learner`.

### `create_order` — payment link for an existing learner
- **Input:** `phone?`/header, `courseId`, `batchId?`, `idempotencyKey?`. The learner must exist already.
- **Live as:** `POST /api/tools/create_order`.

### `check_payment_status` — gateway-webhook truth
- **Input:** `phone?`/header, `courseId` or `orderId`. Phone-locked: another number's order id → 404.
- **Returns:** order status (`paid` / `pending` / `failed` / `cancelled`), paid amount, link expiry, summary line.
- **Live as:** `POST /api/tools/check_payment_status`.

### `request_team_help` — team support inbox
- **Input:** `phone`, `request`, optional `email`, `category`, and `idempotencyKey`.
- **Behavior:** stores a durable request for a teammate; retries with the same key and payload do not duplicate it.
- **Live as:** `POST /api/tools/team_help`.

### `regenerate_payment_link` — fresh link for an unpaid order
- **Input:** `phone?`/header, `courseId` or `orderId`; capped by the workspace regeneration policy.
- **Live as:** `POST /api/tools/regenerate_payment_link`.

## 📋 Designed (contract written, not built)

| Tool | Input | Purpose |
| --- | --- | --- |
| `join_waitlist` | topic, phone? | Record unmet-course demand |
| `lookup_order` | phone or orderId | Find an order |
| `get_refund_status` | phone + courseId/orderId | Check refund claim |
| `create_refund_request` | phone, order id, reason | Open refund claim for the team (human approves) |
| `escalate_conversation` | phone, summary, tags, priority, idempotency key | Alert the best available teammate by email and live dashboard notification |
| `send_whatsapp_message` | recipient, text/template | 🚫 blocked on Kipps outbound |

## 🧭 Planned (from the enrollment/payment design)

### `enroll_learner`
- **Input:** `name`, `phone` (required), `email?`, `courseId`, `batchId?`, `source` (`order` | `demo` | `manual`), idempotency key.
- **Behavior:** find-or-create contact by phone → create enrollment (one per contact per course) → seat held. Payment is **not** a precondition.
- **Returns:** learner id, courseId, batchId, enrollment id.

### `get_learner_status`
- **Input:** `phone` (conversation phone from the agent prompt).
- **Returns:** every course the person is in, batch, learner status, progress %. Phone-locked read.

### `get_course_progress`
- **Input:** `phone`, `courseId`.
- **Returns:** progress %, current module, attendance rate. Phone-locked read.

### `request_demo` — implemented
- **Input:** `name`, `phone`, required `email`, `courseId`, optional `batchId`, `note`.
- **Behavior:** idempotent demo registration, reservation/approval/waitlist policy and attendance cap. No tags or activity entries.
- **Returns:** plain text status and session time; Meet link only when approved and link sharing is enabled.
- **Contract:** [request_demo](kipps/tools-api.md#request_demo).

### `check_demo_history`
- **Input:** `phone` (+ optional `courseId`).
- **Returns:** demos attended, whether another free demo is allowed.

## Out of scope for tools (by design)

- Rejecting unknown Meet joiners → Google Meet's waiting room.
- Marking attendance → human (or a future verified Google Meet API import).
- Broadcast/nudge sending → needs Kipps outbound (🚫 TBD).

## Adding a new tool

1. Add a section here with input/behavior/policy.
2. Write the full contract in `kipps/tools-api.md` before implementing.
3. Implement in `apps/api/routes/tools/<tool_name>.py`, pure rules in
   `packages/core/`, test in `apps/api/tests/`.
4. Move it to ✅ in this file.

Proposed learner lookup: [get_learner_context](kipps/learner-context-proposal.md) (not implemented).
