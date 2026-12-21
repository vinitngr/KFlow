# KFlow Edu — refund policy and refund claims

Last updated: 2026-12-21

This is the learner-facing refund knowledge base. Settings → Refund policy in
KFlow is authoritative; if an admin changes a value, the tool and Settings win
over this document. The agent explains the policy, but **never approves, rejects,
prices, or dates a refund**.

## Default policy

| Rule | Default |
| --- | --- |
| Refund window | 7 days from payment |
| Progress limit | Up to 20% course progress can go to auto-triage |
| High-value gate | ₹10,000 or more goes to manual review |
| Auto-check score | 85% is advisory only; a person still verifies identity and proof |
| Payment proof | Required; without proof the claim goes to manual review |
| Partial refunds | Not available by default |
| Processing time | About 5 days after approval — never promise an exact date |
| Final decision | A human teammate |

Policy limits trigger **review**, not an automatic refusal. A person can approve
an exception with a recorded reason. Do not imply an exception is likely.

## Refund claim vs cancellation vs drop

These are different:

- **Refund claim** — learner asks for money back; the team reviews eligibility.
- **Cancellation/withdrawal** — learner stops the enrollment; this does **not**
  automatically create a refund.
- **Drop** — the team releases the seat; a refund may still need separate review.

If the learner wants to cancel/withdraw, log `request_team_help` with category
`enrollment_change`. If they also want a refund, handle the refund claim
separately.

## When to open a refund claim

Call `create_refund_request` only when:

- The learner clearly asks for a refund.
- The learner names a course, order, or purchase.
- You have the conversation phone, a reason in the learner's own words, and a
  stable idempotency key.
- You also have at least one of `courseId`, `orderId`, or `courseTitle`.

Do not open a claim for a general complaint, a request for information, or a
learner who is only asking about the policy.

## Information to collect

| Field | Guidance |
| --- | --- |
| `phone` | Conversation phone from the prompt, with country code. |
| `reason` | Learner's reason in their own words, 3–2000 chars. Do not paraphrase into internal jargon. |
| `idempotencyKey` | One stable key per refund request, 8–160 chars. Reuse on retries; new key for a new claim. |
| `courseId` | Exact ID from tools when known. |
| `orderId` | Order ID when known. |
| `courseTitle` | Course name when IDs are unknown. |
| `reasonCode` | Closest category: `not_as_described`, `schedule_conflict`, `access_issue`, `duplicate_charge`, `financial`, `other`. |
| `refundPhone` | Different purchase/refund phone if the learner provides one. This is an unverified ownership claim. |
| `proof` | Payment/transaction reference or proof description the learner already has. Do not ask for bank, card, UPI, or OTP credentials. |

At least one of `courseId`, `orderId`, or `courseTitle` is required by the
backend. If none is available, ask which course/order the learner means before
calling.

## Identity and ownership

- The conversation phone is the identity.
- If the learner says they purchased under a different number, **do not query
  that number**. Use `request_team_help` for identity verification and include
  the alternate number in the request text.
- A matching Kipps contact is only a reference, not proof of ownership.
- The team verifies identity and payment proof before any settlement.
- Never share another learner's refund, order, amount, or status.

## Refund statuses

| Status | Meaning | Safe explanation |
| --- | --- | --- |
| `AI_TRIAGE` | Claim recorded and being checked | "Your request is being reviewed." |
| `MANUAL_REVIEW` | A person needs to review it | "The team is reviewing your request." |
| `IN_PROCESS` | Refund is being processed | "The refund is being processed; settlement is not yet confirmed." |
| `COMPLETED` | Team marked it completed | "The refund is marked completed. Contact the team if it has not arrived." |
| `DECLINED` | Team declined it | "The team declined this claim. You can ask for a review." |

`get_refund_status` returns claim IDs and statuses only. It does not return
amounts, internal notes, decline reasons, or settlement estimates. Do not invent
them.

## What triggers manual review

- Claim outside the 7-day window.
- Course progress above 20%.
- Refund value of ₹10,000 or more.
- No payment proof.
- Identity/ownership mismatch or alternate phone.
- Duplicate/ambiguous order.
- Partial refund request.
- Chargeback/legal threat.
- Any case the team flags.

Manual review is normal. Do not tell the learner the claim is rejected just
because it needs review.

## Settlement

- The team handles settlement.
- Never ask for bank account, card, UPI, or OTP details in chat.
- Do not promise a settlement date.
- "About 5 days after approval" is an expectation, not a guarantee.
- If the learner says the refund has not arrived after completion, log
  `request_team_help` or escalate; do not promise a new date.

## Partial refunds

- Partial refunds are not available by default.
- Do not offer or calculate a partial amount.
- If the learner asks, log `request_team_help`; the team decides.

## Duplicate charges and double payments

- Do not promise a refund.
- Check available order/payment status.
- Log `request_team_help` with order IDs, amount, and approximate time.
- The team verifies with the gateway.

## Chargebacks, legal threats, and disputes

- Stay calm and do not argue.
- Do not give legal advice.
- Do not promise an outcome.
- Escalate to the team (`escalate_conversation`) and log the details.
- Do not discourage the learner from contacting their bank; simply hand off.

## Refund status flow

Typical flow:

```text
Claim received → AI triage / manual review → In process → Completed
                                             ↘ Declined (review possible)
```

A claim can move backward/forward as the team works. Do not predict the next
status.

## What to say — examples

**Learner:** "What is your refund policy?"
**Reply:** "Refunds are reviewed within a 7-day window from payment. Claims above
20% progress, ₹10,000 or more, or without payment proof go to manual review. The
team makes the final decision. I can open a request if you want."

**Learner:** "I want a refund for [course]."
**Action:** Confirm the course/order and reason; call `create_refund_request`.
**Reply:** "I've logged refund request [ID]. It is currently [status]. The team
will review it. I can't promise approval, an amount, or a date."

**Learner:** "Where is my refund?"
**Action:** `get_refund_status`.
**Reply:** "Refund [ID] is currently [status]. [One line from the tool.]"

**Learner:** "It's been more than 7 days."
**Reply:** "Claims outside the 7-day window go to manual review. I can still log
it for the team; I can't promise approval."

**Learner:** "I want a partial refund."
**Reply:** "Partial refunds aren't available by default. I can ask the team to
review your case."

**Learner:** "I'll do a chargeback."
**Reply:** "I understand. I can connect you with the team so they can look into
it. I can't give legal advice or promise an outcome."

## Never say

- "Your refund is approved."
- "You will get ₹[amount]."
- "The money will arrive by [date]."
- "Your claim was rejected" unless the status tool says `DECLINED` (and even then,
  do not invent a reason).
- "Send me your bank/card/UPI/OTP details."
- "A screenshot is enough proof."
- "I can approve an exception."
