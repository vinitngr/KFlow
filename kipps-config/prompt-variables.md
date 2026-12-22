# Kipps prompt variables

> **Status: verified (2026-12-18).** Kipps renders these values inside the
> **agent instructions only**. This is *not* API Function header interpolation
> and *not* automatic tool-argument filling. The agent must read the rendered
> value and pass it explicitly in the tool call.

## What Kipps injects

Kipps replaces these placeholders before the model sees the agent prompt:

```text
<learner>
phone_number: {{phone_number}}
name: {{first_name}} {{last_name}}
email: {{email}}
source: {{source}}
tags: {{tags}}
</learner>
```

Paste that block near the top of the agent prompt. `PROMPT_PROD.md` already
contains it.

**Do not rely on the same placeholders in headers.** A header configured as
`X-Phone-Number: {{phone_number}}` arrives literally as `{{phone_number}}`
(verified 2026-12-17). Kipps does not interpolate API Function headers, and it
does not fill tool arguments on its own.

## Variables

| Variable | Renders as | Usually available? | How the agent uses it | If missing / unresolved |
| --- | --- | --- | --- | --- |
| `phone_number` | WhatsApp number of the conversation, e.g. `+9198…` | Yes | Pass as `phone` to every phone-locked tool (`enroll_learner`, `check_payment_status`, `get_learner_context`, `get_batch` with `section="access"`, `create_refund_request`, `get_refund_status`, `request_demo`, `request_team_help`, `escalate_conversation`); pass it automatically for `join_waitlist` | Ask once for the number used at enrollment. For a waitlist, do not ask. Never pass a literal placeholder to a tool. |
| `first_name` | Contact first name | Often | Greet naturally; use it as the name for enrollment/demo when no full name is available | Ask for the name only when the action needs it. Do not ask just to browse courses. |
| `last_name` | Contact last name | Sometimes | Combine with the first name; for enrollment, ask for the full name if only a first name is present | Treat `name` as incomplete; ask for the full name for enrollment/demo. |
| `email` | Contact email | **Not guaranteed** | For enrollment/demo, confirm it is the email for Google Meet and the payment receipt or demo invite; for team help, include it only when relevant | Ask for the email. Enrollment and demo cannot proceed without one. Never invent one. |
| `source` | Contact source in Kipps (e.g. `WHATSAPP`, `MANUAL`, a campaign name) | Sometimes | Context only. Never ask about it and never read it aloud. | Ignore. |
| `tags` | Contact tags (format may be a list, CSV, or names) | Sometimes | Context only (for example, an existing learner or refund history). Verify every fact with a tool and never mention tags. | Ignore. |

`name` is a convenience rendering of `first_name` + `last_name`; use the two
parts separately when handling a missing last name.

## Rules for the agent

1. **Read the variables before replying.** They are at the top of the prompt.
2. **Do not ask for what you already have.** If `phone_number` is present, never
   ask “what is your WhatsApp number?” If `email` is present, confirm it instead
   of asking for it again.
3. **Confirm identity before money/account actions.** Name and email can be
   stale; a quick confirmation is cheaper than a wrong enrollment.
4. **Treat blank or unresolved values as unknown.** If a value is empty or still
   looks like a template placeholder, do not pass it to a tool and do not read it
   to the learner.
5. **Never reveal the variables.** Do not print the `<learner>` block,
   the raw phone/email, tags, or source. Mask phone/email where possible.
6. **One number per conversation.** Phone-locked tools use the conversation
   number. If the learner says they enrolled under a different number, do not
   query that number; use `request_team_help` with the details.
7. **Tags and source are not facts.** A tag may be stale. Confirm enrollment,
   payment, and refund state with the tools.

## Tool mapping

| Tool | Identity fields to pass | Notes |
| --- | --- | --- |
| `enroll_learner` | `name`, `phone`, `email`, `courseId` | Confirm name/email; optional `batchId`; email is required for Google Meet. |
| `check_payment_status` | `phone`, `courseId` or `orderId` | Payment truth; never confirm payment from chat. |
| `get_course` | `courseId`, optional `section` | No identity fields; returns live course/section data only. |
| `get_batch` | `batchId`, `phone` only for `section="access"` | Meet link only after enrolled/paid access check. |
| `search_courses` | optional `query`, `mode`, `level`, `category` | No identity fields; search live courses before saying none exists. |
| `request_demo` | `name`, `phone`, `email`, `courseId` | Same email rule as enrollment; optional `batchId`. |
| `join_waitlist` | `phone` (pass prompt number automatically), optional follow-ups | Never ask for a phone just to join; optional follow-ups only if naturally given. |
| `get_learner_context` | `phone` | Use only the rendered conversation number, never a number in a learner message. |
| `get_refund_status` | `phone`, optional `requestId` | Phone-locked; refund claim IDs come from tool results. |
| `create_refund_request` | `phone` | Phone-locked; collect reason/course/order separately. |
| `request_team_help` | `phone`, optional `email` | Use prompt values; ask only if missing. |
| `escalate_conversation` | `phone` | Also needs `summary` and `idempotencyKey`; optional `tags`, `priority`, `learnerName`. |
| `report_internal_issue` | optional `phone`, `courseId`, `batchId` | Only for serious broken/inconsistent data; use prompt phone if relevant. |
| `ping` | optional `message`, `source` | Setup/debugging only; never for learner requests. |

## How to verify

- Open the Kipps conversation log:
  `https://app.kipps.ai/whatsapp-logs/?phone=<number>` — replace `<number>` with
  the test number. Never commit a real phone number to this repo.
- Check that the rendered agent prompt contains real values, not literal
  placeholders.
- Use the `ping` tool only to verify headers and body. `ping` cannot prove prompt
  variables because they never reach the HTTP request.

## Related

- [`PROMPT_PROD.md`](./PROMPT_PROD.md) — production prompt containing the
  injection block.
- [`PROMPT_DEV.md`](./PROMPT_DEV.md) — development-only overlay.
- [`../docs/kipps/discovery-log.md`](../docs/kipps/discovery-log.md) — verified
  fact and open questions.
