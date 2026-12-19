# Learner context tool proposal

Status: implemented in KFlow; pasteable configuration at `kipps-config/tools/get_learner_context.json`. Installation in Kipps is not verified.

Add one read-only `get_learner_context` tool. The agent can discover the caller's
records before asking them to remember course names, batches or internal IDs.

## Input

| Field | Meaning |
| --- | --- |
| `phone` | Required conversation phone from the dynamic agent prompt. Never substitute a number from a learner message. |
| `section` | `summary` (default), `courses`, `demos`, `payments`, `refunds`, or `all`. |
| `query` | Optional rough course name/topic, up to 200 characters; searches only this caller's records. |
| `courseId` | Optional exact ID returned by a previous tool; must still belong to this caller. |
| `limit` | Default 5, maximum 20 course matches. If `hasMore` is true, narrow the query. |

Reject simultaneous `query` and `courseId`. Normalize phone before lookup.
Resolve course matches from enrollments, demo registrations and orders, including
historical/non-live courses. A contact record alone does not mean enrollment.
Do not expose global contact search or accept arbitrary contact IDs.

## Output

Use structured JSON with `ok`, `found`, `matches`, `hasMore`, `asOf`, and a
short `summary`. An empty result means no matching stored records, not proof the
person never paid or studied. Distinguish unknown, absent and unpaid.

Each match always carries `courseId`, `courseTitle`, and a short status summary.
Include only the requested sections:

| Section | Fields per course |
| --- | --- |
| courses | `enrollmentId`, status, `batchId`, batch name, schedule/timezone, progress if recorded |
| demos | `registrationId`, pending/approved/waitlisted/rejected status, preferred batch, session time, attendance count, allowance remaining (`null` for unlimited) |
| payments | `orderId`, exact order status, amount and currency, paid timestamp if known; refund state separate from payment state |
| refunds | `refundId`, linked `orderId`, request status, amount/currency, submitted/updated timestamps and learner-facing next step |
| summary | Small counts and course match summaries; no detailed history |
| all | All four detail sections, still paginated |

Bound nested histories to the latest 5 rows with explicit `hasMore` flags, so
one course cannot generate an unlimited response. Internal
IDs are for subsequent tool calls; they are not required in conversational replies.
Do not return internal notes, tags, staff assignments, gateway payloads, credentials,
or other learners' information. Joining/payment links remain in their dedicated
tools, where authorization and current eligibility can be checked again.

## Identity and authority

The current integration authenticates the tool caller with an API key and trusts
the agent to pass the prompt phone. A prompt value is not cryptographic proof of
learner identity. Header/body mismatch checks help catch mistakes but cannot stop
an authenticated caller choosing another phone if neither is independently bound.
For private context, prefer a server-verified conversation identity or a signed
binding once Kipps supports a verified contract. That Kipps mechanism remains TBD;
do not invent a header or signature contract. Until then, explicitly accept this
trust limitation before enabling broad personal-data lookup.

Every follow-up operation must independently check record ownership against the
resolved phone; an ID from an earlier response is never authorization. The agent
may discover records and explain status. It cannot mark payments paid, approve
refunds, override demo limits, change attendance, or transfer enrollments.

## Example conversation

Learner: “I want a refund for that AI course, I forgot the name.”

Agent calls `get_learner_context` with the prompt phone, `section: "all"`,
`query: "AI"`. If two courses match, it asks: “Do you mean Applied AI Workflows,
Evening Cohort, or AI Foundations, Weekend Cohort?” It keeps their IDs internally.

After the learner identifies the course, it can say “I found your payment for
Applied AI Workflows. What is the reason for your refund request?” It checks for
an existing claim, obtains confirmation to submit, and uses the existing refund
intake tool with the resolved ID. It reports the actual decision/status returned;
submitting a request never means a refund was approved or money was returned.

A demo-only match should be described as a demo registration. An unpaid order
should be described as awaiting payment. Ask focused clarification whenever
multiple matches remain, and never silently choose a course for a mutation.
