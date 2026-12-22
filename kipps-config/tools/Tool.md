# Kipps tool definitions

All tools in this folder are OpenAI-style function JSON. Kipps calls them as
`POST` with a JSON body and authenticates with
`Authorization: Bearer <KFLOW_TOOL_API_KEY>` (or `X-API-Key`).

Agent-facing responses should be compact text:

```json
{ "ok": true, "result": "..." }
```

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
| `search_courses` | Read | `POST` | `/api/tools/courses/search` | — | `query`, `mode`, `level`, `category` | Exists |
| `get_course` | Read | `POST` | `/api/tools/courses/get` | `courseId` | `section` (`overview`, `batches`, `syllabus`, `demo`, `all`) | Exists |
| `get_batch` | Read | `POST` | `/api/tools/batch` | `batchId` | `phone` (for `access`), `section` (`overview`, `schedule`, `holidays`, `seats`, `access`, `all`) | Exists |
| `join_waitlist` | Write | `POST` | `/api/tools/waitlist` | `topic` | `phone`, `preferredMode`, `level`, `budgetMin`, `budgetMax`, `notes` | Exists |
| `enroll_learner` | Write | `POST` | `/api/tools/enroll_learner` | `name`, `phone`, `email`, `courseId` | `batchId` | Exists |
| `get_learner_status` | Read | `POST` | `/api/tools/learner_status` | `phone` | `courseId`, `section` (`summary`, `payment`, `schedule`, `access`, `all`) | Route to add |
| `get_learner_context` | Read | `POST` | `/api/tools/get_learner_context` | `phone` | `query`, `courseId`, `section`, `limit` | Exists |
| `report_internal_issue` | Write | `POST` | `/api/tools/report_issue` | `issue`, `category` | `severity`, `courseId`, `batchId`, `phone` | Exists |
| `request_team_help` | Write | `POST` | `/api/tools/team_help` | `phone`, `request` | `email`, `category` (`email_change`, `certificate`, `payment_receipt`, `enrollment_change`, `account_issue`, `other`), `idempotencyKey` | Exists |

## Planned tools

| Tool | Type | Purpose |
| --- | --- | --- |
| `get_batch` | Read | Batch-level schedule, holidays, seats, and gated Meet access |
| `request_demo` | Write | Reserve a demo class seat (pending approval / auto-approve per policy) |
| `get_course_material` | Read | Enrolled learners: list/access module files (gated like Meet access) — future |
| `get_refund_status` | Read | Read a refund claim and its timeline |
| `create_refund_request` | Write | Open a refund claim for review (policy checked by KFlow) |
| `escalate_conversation` | Write | Alert the best available teammate and open a human handoff |

## Deliberately skipped / merged

| Tool | Decision |
| --- | --- |
| `check_payment_status` | Merged into `get_learner_status(section="payment")` |
| `get_class_access` | Merged into `get_learner_status(section="access")` |
| `create_order` | Skip — `enroll_learner` is idempotent |
| `regenerate_payment_link` | Skip for agent — team can regenerate manually |
| `get_batch_meet_url` | Skip — Meet URL belongs to gated batch access |

## Rules

- Meet URL is never exposed by public course discovery. It is returned only
  when the learner is enrolled and access is allowed.
- `enroll_learner` requires `email`: the mentor admits learners to Google Meet
  using that email. If Kipps provides an email in the prompt, confirm it before
  enrolling; otherwise ask. Same rule for `request_demo`.
- Demo info surfaces through `get_course(section="demo")` plus one "free demo available" line in search/get overview when a course has a demo enabled.
- `request_demo` requires `name`, `phone`, `email` (email for the Meet invite, same rule as enrollment); it reserves a pending seat, auto-approves when the demo policy allows, and returns the Meet link only once approved.
- Refund policy is NOT a tool. It lives in the Kipps KB (`kipps-config/kb/refund-policy.md`) so the agent can explain it; final eligibility is only ever checked by `create_refund_request` on the backend.
- Payment status comes from the gateway, never from the agent.
- Requests the agent cannot handle (email change, certificate, receipt/invoice, enrollment change) go through `request_team_help` — logged for the team to fix and follow up manually. No promises of result or timeline.
- Feedback/sentiment: NO backend tool. Use Kipps' built-in Tag Contact with a controlled vocabulary — experience tags `Good experience`, `Needs help`; sentiment tags `Angry`, `Frustrated`. One experience/sentiment tag per contact at a time (replace, never accumulate).
- Ask for feedback ONLY once, near the end of a resolved conversation — never in regular course/link/payment chats.
- Use `report_internal_issue` for wrong/truncated Meet links, broken payment
  links, inconsistent course data, or tool errors.
