# Kipps tool definitions

All tools in this folder are OpenAI-style function JSON. Kipps calls them as
`POST` with a JSON body and authenticates with
`Authorization: Bearer <KFLOW_TOOL_API_KEY>` (or `X-API-Key`).

Agent-facing responses should be compact text:

```json
{ "ok": true, "result": "..." }
```

## Current tools

| Tool | Type | Method | Endpoint | Required arguments | Optional arguments | Backend |
| --- | --- | --- | --- | --- | --- | --- |
| `search_courses` | Read | `POST` | `/api/tools/courses/search` | — | `query`, `mode`, `level`, `category` | Route to add |
| `get_course` | Read | `POST` | `/api/tools/courses/get` | `courseId` | `section` (`overview`, `batches`, `syllabus`, `demo`, `all`) | POST route to add |
| `join_waitlist` | Write | `POST` | `/api/tools/waitlist` | `topic` | `phone`, `preferredMode`, `level`, `budgetMin`, `budgetMax`, `notes` | Exists |
| `enroll_learner` | Write | `POST` | `/api/tools/enroll_learner` | `name`, `phone`, `email`, `courseId` | `batchId` | Exists |
| `get_learner_status` | Read | `POST` | `/api/tools/learner_status` | `phone` | `courseId`, `section` (`summary`, `payment`, `schedule`, `access`, `all`) | Route to add |
| `report_internal_issue` | Write | `POST` | `/api/tools/report_issue` | `issue`, `category` | `severity`, `courseId`, `batchId`, `phone` | Route to add |

## Planned tools

| Tool | Type | Purpose |
| --- | --- | --- |
| `get_batch` | Read | Batch-level schedule, holidays, seats, and gated Meet access |
| `escalate_conversation` | Write | Hand a conversation to a human |
| `get_refund_status` | Read | Read a refund claim and its timeline |
| `create_refund_request` | Write | Open a refund claim for human approval |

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
  using that email.
- Payment status comes from the gateway, never from the agent.
- Use `report_internal_issue` for wrong/truncated Meet links, broken payment
  links, inconsistent course data, or tool errors.
