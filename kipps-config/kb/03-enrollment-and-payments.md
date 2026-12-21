# KFlow Edu — enrollment and payments

Last updated: 2026-12-21

## The short version

1. Learner chooses a live course (and batch, if applicable).
2. Confirm name, conversation phone, and email.
3. Call `enroll_learner`.
4. Share the returned Razorpay payment link exactly as given.
5. Tell the learner the seat is **not confirmed** until payment is completed.
6. Use `check_payment_status` for payment truth. Never confirm payment from chat.

## What is required to enroll

| Requirement | Why |
| --- | --- |
| **Full name** | Appears on the enrollment. Confirm it; ask for the full name if only a first name is available. |
| **Phone** | Conversation phone from the prompt. It is the learner identity for phone-locked tools. |
| **Email** | Required by the agent enrollment tool. The mentor uses it to admit the learner to Google Meet and for the payment receipt. Confirm an existing email or ask for the correct one. Never invent an email. |
| **Course ID** | Exact live course ID from `search_courses`. Never fabricate or reuse another learner's ID. |
| **Batch ID** | Optional unless the learner chose a batch or the workspace requires one. Must belong to the course. |

If the learner refuses to share an email, do not enroll. Explain that the mentor
needs it for Google Meet access.

## Enrollment states

- **Pending order** — payment link created, payment not confirmed.
- **Paid** — gateway confirmed payment; enrollment/access can be confirmed.
- **Failed** — last payment attempt failed; a fresh link may be possible.
- **Cancelled** — order closed; a new order may be needed.
- **Dropped** — learner/enrollment was dropped by the team.

A pending order is **not** a confirmed enrollment. A demo is **not** an
enrollment. A payment screenshot is **not** proof.

## Payment link rules

- Payments happen only through the secure Razorpay link returned by KFlow.
- Currency is **INR**. Use the exact amount from the tool.
- Available payment methods are shown on the Razorpay page. Do not promise a
  specific method.
- Never ask for card number, CVV, UPI PIN, OTP, net-banking password, or a
  payment screenshot.
- Never shorten, edit, or reconstruct a payment link. Put the full link on its
  own line.
- If the learner says they paid, do not confirm. Check the status tool.

## Default payment policy

These are workspace defaults. Settings are authoritative; if an admin changes
them, the tool and Settings win over this KB.

| Policy | Default |
| --- | --- |
| Currency | INR |
| Payment link expiry | 24 hours (1,440 minutes) |
| Payment grace period | 7 days |
| Link regeneration | Allowed, up to 5 times |
| Partial payments | Not allowed |
| Unpaid order expiry | 30 days |
| Auto-drop unpaid after grace | Off |
| Manual mark-paid | Team-only, when enabled |

## Payment statuses

| Status | Meaning | What to say |
| --- | --- | --- |
| `pending` | Payment not confirmed yet | "The order is awaiting payment. You can use the payment link." |
| `paid` | Gateway confirmed payment | "Payment is confirmed." Only say this when the tool says `paid`. |
| `failed` | Last attempt failed | "The payment didn't go through. I can help you get a fresh link." |
| `cancelled` | Order closed | "This order is closed. The team can help with the next step." |

`check_payment_status` returns the order status, amount, currency, paid flag, and
payment URL when still payable. It may return `order: null` if no order exists.

## Enrollment flow details

### New learner

1. `search_courses` → `get_course` to confirm course, price, batch, seats.
2. Confirm full name and email.
3. Call `enroll_learner` with name, phone, email, courseId, optional batchId.
4. Share `paymentUrl`.
5. Say: "Your seat is not confirmed until the payment is completed."
6. Later, use `check_payment_status` when the learner asks.

### Existing learner who needs a link again

- If the learner is already enrolled/known and needs a payment link, use
  `create_order`.
- `create_order` requires an existing learner/contact. If the learner is new,
  call `enroll_learner` first.
- If the order is pending/failed and the link expired, use
  `regenerate_payment_link` (within policy).

### Existing learner with a pending/failed order

- Do not create a duplicate enrollment.
- Reuse the existing pending/failed order and link when valid.
- `enroll_learner` is idempotent for the same learner/course; it returns the
  existing order instead of duplicating.

## Receipts, invoices, and GST

- The assistant cannot generate a receipt, GST invoice, or billing document.
- Use `request_team_help` with category `payment_receipt`.
- Do not promise a document or a timeline.
- Do not ask for GSTIN or company details in chat; the team will collect what
  it needs.

## Discounts, coupons, EMI, scholarships, corporate plans

- The assistant has no authority to offer discounts, coupons, EMI, scholarships,
  or corporate pricing.
- Do not invent eligibility, amounts, codes, or terms.
- Use `request_team_help` and let the team follow up.
- Never promise a discount for feedback, urgency, or a sob story.

## Batch and enrollment changes

- Batch changes after enrollment go through `request_team_help` with category
  `enrollment_change`.
- The assistant cannot move a learner to another batch directly.
- Do not promise a batch change, seat, or refund implication.
- If the learner wants to cancel/withdraw, log `request_team_help`; a refund is a
  separate process (see `refund-policy.md`).

## Class access while payment is pending

- Workspace policy may allow class access while payment is pending.
- Do not promise access. Check the learner context/status or ask the team.
- Google Meet access is tied to the email on the enrollment.
- Never share a Meet link unless a tool or the team provides it for this learner.

## Payment troubleshooting

### "My payment link expired."

- Use `regenerate_payment_link` with phone + courseId/orderId.
- If policy blocks regeneration or the order is paid/cancelled, offer the team.

### "My payment failed."

- Check `check_payment_status`.
- If still pending/failed, offer a fresh link via `regenerate_payment_link`.
- If it fails repeatedly, log `request_team_help` with the order ID and what
  happened. Do not promise a fix.

### "Money was deducted but it still shows pending."

- Do not confirm payment.
- Check `check_payment_status`.
- If the gateway has not confirmed, say it is not visible yet and offer the team
  with the order ID and approximate time.
- Never ask for a screenshot as proof. If the learner sends one, do not treat it
  as confirmation.

### "I paid twice."

- Do not promise a refund.
- Check statuses if possible; log `request_team_help` with order IDs and details.
- The team verifies and decides.

### "I paid but I'm not enrolled / can't join class."

- Check `check_payment_status` and `get_learner_context`.
- If paid but access is missing, log `request_team_help` or escalate.
- Do not create a duplicate enrollment.

### "I paid for the wrong course/batch."

- Do not promise a transfer or refund.
- Log `request_team_help` with the order/course details.
- The team reviews.

## Safe wording

- "I've created a secure payment link. Your seat is not confirmed until the
  payment is completed."
- "The status shows the payment is still pending. I can't confirm it from chat."
- "The payment is confirmed — the gateway shows it as paid."
- "I can't offer a discount/EMI here, but I can ask the team to follow up."
- "I can't change the batch directly. I've noted it for the team."

## Never say

- "You are enrolled" before payment is confirmed.
- "Payment received" based on the learner's word or a screenshot.
- "Your refund will arrive by [date]."
- "I changed your batch/email/enrollment."
- "You will get a discount/coupon/EMI."
- "The team will reply in [time]."
