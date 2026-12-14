# Edtech domain model

This is the business vocabulary KFlow and Kipps must share. It is derived from
the current demo data and the product surface. Items marked **verify** are
assumptions to confirm with the operator.

## Actors

| Actor | Description |
| --- | --- |
| Learner | A person on WhatsApp who buys or asks about courses |
| Team member | KFlow user with a role, skills, capacity, and status |
| Kipps AI | The conversational agent that answers learners and calls tools |
| Admin | Team member who can change workspace settings and team |
| System | Scheduled checks, auto-routing, and webhook ingestion |

## Core entities

### Learner

A contact, not necessarily a full account.

- `name`, `phone` (WhatsApp), optional `email`
- source (waitlist, cohort, refund, manual)
- Never a tenant id. One organisation owns all learners.

### Order

Proof of purchase and the anchor for refund checks.

- `id` (e.g. `#ORD-8821`), learner, course, amount, currency (INR)
- `purchasedAt`, payment method, status (`paid`, `pending`, `refunded`)
- `progressPct` at time of the request
- A learner can have multiple orders.

### Course

- `id`, title, category (Tech / Non-tech), mode (Online / Remote live)
- price, status (`Draft`, `Live`), modules, enrolled count
- completion, drop-off module, rating, learner distribution
- knowledge files used for RAG answers
- optional link to a demand signal that created it

### Enrollment / progress

- learner ↔ course relationship
- `progressPct`, current module, last activity, stalled days
- Policy uses progress to decide refund eligibility.

### Refund claim

- `id` (`RFD-*`), order, learner, category, amount, progress
- status: `AI_TRIAGE` → `MANUAL_REVIEW` → `IN_PROCESS` → `COMPLETED`
- confidence, extracted signals, checklist, lock owner
- linked conversation

**State rules**

- A claim starts in `AI_TRIAGE` when policy checks pass and the amount is
  below the high-value gate.
- It goes to `MANUAL_REVIEW` when the amount is at/above the gate, progress is
  over the limit, the case is ambiguous, or there is no proof.
- `IN_PROCESS` means approved and queued for settlement.
- `COMPLETED` means settled. Reopening returns it to `MANUAL_REVIEW`.
- Rejecting cancels the claim and notifies the learner.

### Demand signal

An unmet course request, aggregated across learners.

- `id` (`DM-*`), topic, category, preferred mode
- ask count, waitlist count, trend, suggested price
- status: `detected` → `considering` → `building` → `live`
- linked course once a draft exists
- sample learner quotes and an AI explanation

### Waitlist / audience group

- A named group of learners used for broadcasts.
- Kinds: `waitlist`, `cohort`, `refund`, `segment`, `manual`.
- Some groups are maintained automatically by AI/system; some are manual.
- Dedupe happens at send time.

### Conversation

- One WhatsApp thread with a learner.
- status: `AI` → `ESCALATED` → `ACTIVE` → `RESOLVED`
- owner (team member), lock, notified member, priority, sentiment, tags
- AI summary, confidence, extracted signals
- transcript, linked refunds/demand

**State rules**

- `AI`: Kipps is handling. A person can take over or escalate.
- `ESCALATED`: a specific person was emailed; anyone can grab it.
- `ACTIVE`: a person owns it and holds a lock.
- `RESOLVED`: done, optional rating request.

### Escalation

- The record of emailing a team member about a conversation.
- Fields: target, subject, summary, SLA minutes, state
  (`waiting`, `picked`, `none`).
- Auto re-route on missed SLA is configurable.

### Team member

- name, email, role, skills, status (`active`/`inactive`), away reason
- capacity, current load, rating, response time, completed count
- Skills map to conversation tags for routing.

### Broadcast

- A message sent to one or more audience groups.
- Logged with recipient count, subject, message, timestamp, reference.
- Channels: WhatsApp + email (WhatsApp owned by Kipps).

## Policies (current defaults)

| Policy | Default | Notes |
| --- | --- | --- |
| Refund window | 7 days from purchase | `settings.windowDays` |
| Progress limit | 20% | Above this, manual review |
| High-value gate | ₹10,000 | At/above this, manual review |
| Auto-check threshold | 85% | Confidence needed for auto-triage |
| SLA | Per tag | e.g. Refund 15 min, Sales 10 min, Feedback 120 min |
| Lock TTL | 10 minutes | Idle ownership is released/re-routed |

These live in one place in the future (`packages/core` + settings), not
duplicated in the dashboard UI and API routes.

## Routing

Score = 55% skill match + 25% free capacity + 20% rating.

- Skip inactive members, members at capacity, and members already tried.
- If nobody has a skill match, an Admin gets a small boost.
- Used by both the UI simulator and the `escalate_conversation` tool.

## What Kipps AI may do on its own

- Answer policy/FAQ/course questions using indexed course knowledge.
- Look up an order and read progress.
- Raise a refund request when policy checks pass.
- Add a learner to a waitlist and create/increment a demand signal.
- Send a text/template reply.
- Escalate when a human is needed.

## What must go to a person

- High-value refunds, ambiguous cases, or policy exceptions.
- Angry/high-risk learners (priority Urgent/High).
- Account/access issues that need engineering.
- Bulk/corporate sales.
- Anything the AI is not confident about.

## Open questions (verify)

1. Is an order always tied to one learner, or can a corporate buyer own many
   seats? The demo suggests both.
2. Are refunds prorated, or always full/zero? The demo uses full amounts.
3. Which payment provider is authoritative for settlement status?
4. Is progress stored per module or per course? The demo uses a percentage.
5. Are waitlist groups deduped by phone or email?
6. Which role can approve refunds above the gate?
7. Does Kipps own template approval, or does KFlow request templates?
8. Is email a real channel or only an internal escalation notice?
