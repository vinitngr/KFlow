# Kipps tool definitions

All tools in this folder are OpenAI-style function JSON. Kipps calls them as
`POST` with a JSON body and authenticates with
`Authorization: Bearer <KFLOW_TOOL_API_KEY>` (or `X-API-Key`).

Agent-facing responses are structured JSON (temporary format while Kipps
WhatsApp formatting is stabilised):

```json
{ "ok": true, "outcome": "...", "message": "...", "notes": [] }
```

Some tools also include a short `summary` (for example `check_payment_status`,
`enroll_learner`, and `join_waitlist`); read `message`/`summary` first and use
the structured fields as data. Each tool's exact response shape is documented in
its `kipps-config/tools/*.json` file.

## Learner identity and prompt variables

Kipps injects `phone_number`, `first_name`, `last_name`, `email`, `source`, and
`tags` into the **agent prompt only** (see
[`../prompt-variables.md`](../prompt-variables.md)). Kipps does not interpolate
API Function headers and does not auto-fill tool arguments.

- The agent reads `phone_number` from the prompt and passes it as `phone` to the
  phone-locked tools. Never ask for the number when it is already in the prompt;
  ask only when it is missing or unresolved.
- For `enroll_learner` and `request_demo`, the agent confirms the prompt name
  and email. Email is required for Google Meet access; if the prompt has one,
  confirm it, otherwise ask. Never invent an email.
- `source` and `tags` are context only; they are never tool arguments.
- Headers stay static. `X-Phone-Number: {{phone_number}}` arrives literally and
  KFlow treats it as absent.

## Current tools

| Tool | Type | Method | Endpoint | Required arguments | Optional arguments | Backend |
| --- | --- | --- | --- | --- | --- | --- |
| `ping` | Read | `POST` | `/api/tools/ping` | — | `message`, `source`, extra diagnostic fields | Exists |
| `search_courses` | Read | `POST` | `/api/tools/courses/search` | — | `query`, `mode`, `level`, `category` | Exists |
| `get_course` | Read | `POST` | `/api/tools/courses/get` | `courseId` | `section` (`overview`, `batches`, `syllabus`, `demo`, `all`) | Exists |
| `get_batch` | Read | `POST` | `/api/tools/batch` | `batchId` | `phone` (for `access`), `section` (`overview`, `schedule`, `holidays`, `seats`, `access`, `all`) | Exists |
| `get_learner_context` | Read | `POST` | `/api/tools/get_learner_context` | `phone` | `section`, `query`, `courseId`, `limit` | Exists |
| `check_payment_status` | Read | `POST` | `/api/tools/check_payment_status` | `phone` | `courseId` or `orderId` | Exists |
| `enroll_learner` | Write | `POST` | `/api/tools/enroll_learner` | `name`, `phone`, `email`, `courseId` | `batchId` | Exists |
| `request_demo` | Write | `POST` | `/api/tools/request_demo` | `name`, `phone`, `email`, `courseId` | `batchId`, `note` | Exists |
| `join_waitlist` | Write | `POST` | `/api/tools/waitlist` | `topic` | `phone`, `preferredMode`, `level`, `budgetMin`, `budgetMax`, `notes`, `interestLevel` | Exists |
| `create_refund_request` | Write | `POST` | `/api/tools/create_refund_request` | `phone`, `reason`, `idempotencyKey` | `refundPhone`, `reasonCode`, `courseTitle`, `proof`, `courseId`, `orderId` | Exists |
| `get_refund_status` | Read | `POST` | `/api/tools/refund_status` | `phone` | `requestId` | Exists |
| `request_team_help` | Write | `POST` | `/api/tools/team_help` | `phone`, `request` | `email`, `category`, `idempotencyKey` | Exists |
| `escalate_conversation` | Write | `POST` | `/api/tools/escalate_conversation` | `phone`, `summary`, `idempotencyKey` | `tags`, `priority`, `learnerName` | Exists |
| `report_internal_issue` | Write | `POST` | `/api/tools/report_issue` | `issue`, `category` | `severity`, `courseId`, `batchId`, `phone` | Exists |

## Deliberately skipped / merged

| Tool | Decision |
| --- | --- |
| `get_learner_status` | Superseded by `get_learner_context` + `get_batch` |
| `lookup_order` | Covered by `check_payment_status` / `get_learner_context` |
| `check_demo_history` | Covered by `get_learner_context` |
| `get_class_access` | Covered by `get_batch(section="access")` |
| `get_batch_meet_url` | Covered by `get_batch(section="access")` |
| `create_order` | Legacy server-only; `enroll_learner` covers it |
| `regenerate_payment_link` | Server-only helper; not exposed to the agent |
| `send_whatsapp_message` | Blocked on Kipps' verified outbound send API |

## Rules

- Meet URL is never exposed by public course discovery. It is returned only by
  `get_batch(section="access")` when the learner is enrolled in that exact batch
  and access is allowed.
- `enroll_learner` requires `email`: the mentor admits learners to Google Meet
  using that email. If Kipps provides an email in the prompt, confirm it before
  enrolling; otherwise ask. Same rule for `request_demo`.
- Demo info surfaces through `get_course(section="demo")` plus one "free demo
  available" line in search/get overview when a course has a demo enabled.
- `request_demo` requires `name`, `phone`, `email` (email for the Meet invite,
  same rule as enrollment); it reserves a pending seat, auto-approves when the
  demo policy allows, and returns the Meet link only once approved and only
  when `sendJoinLink` allows it.
- Refund policy is NOT a tool. It lives in the Kipps KB
  (`kipps-config/kb/refund-policy.md`) so the agent can explain it; final
  eligibility is only ever checked by `create_refund_request` on the backend.
- Payment status comes from the gateway, never from the agent. Use
  `check_payment_status` for the quick answer; use `get_learner_context` for
  broader history.
- Requests the agent cannot handle (email change, certificate, receipt/invoice,
  enrollment change) go through `request_team_help` — logged for the team to fix
  and follow up manually. No promises of result or timeline.
- Feedback/sentiment: NO backend tool. Use Kipps' built-in Tag Contact with a
  controlled vocabulary — experience tags `Good experience`, `Needs help`;
  sentiment tags `Angry`, `Frustrated`. One experience/sentiment tag per contact
  at a time (replace, never accumulate).
- Ask for feedback ONLY once, near the end of a resolved conversation — never in
  regular course/link/payment chats.
- Use `report_internal_issue` only for serious broken data/links or tool errors:
  wrong course/batch data, invalid/truncated Meet link, broken payment link, or
  missing/inconsistent records. Do not use it for normal questions or minor
  issues.
