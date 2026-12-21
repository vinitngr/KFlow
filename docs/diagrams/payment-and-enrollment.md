# Payment and enrollment flow

Razorpay **test mode** only. Gateway credentials live in workspace settings
(write-only), never in env.

```mermaid
sequenceDiagram
  autonumber
  participant K as Kipps tool call
  participant A as KFlow API
  participant P as packages/payments (Razorpay adapter)
  participant R as Razorpay
  participant DB as SQLite

  K->>A: POST /api/tools/enroll_learner<br/>{ name, phone, email, courseId, batchId?, idempotencyKey? }
  A->>A: Enforce enrollment policy<br/>(live course, capacity, email, one active)
  A->>DB: Find-or-create contact + enrollment/order
  A->>P: Create payment link (amount, expiry, reference)
  P->>R: Create payment link (test API)
  R-->>P: link URL + id
  P-->>A: normalized link
  A->>DB: Store order (pending) + link metadata
  A-->>K: summary + payment link

  Note over R,A: Learner pays on the link

  R->>A: POST /api/payments/webhook<br/>X-Razorpay-Signature + X-Razorpay-Event-Id
  A->>P: Verify HMAC over raw body
  A->>DB: Dedupe by (provider, event id)
  A->>A: Resolve order from link reference
  alt fully paid
    A->>DB: Order = paid · ensure enrollment active
  else failed / cancelled / partial
    A->>DB: Apply policy outcome (seat kept, partial recorded)
  end
```

## Order lifecycle

```mermaid
stateDiagram-v2
  [*] --> pending: enrollment / payment link created
  pending --> paid: payment_link.paid webhook
  pending --> failed: payment.failed / cancelled
  failed --> pending: regenerate link
  pending --> pending: regenerate link (within policy)
  pending --> cancelled: expiry sweep / grace passed
  paid --> [*]
  cancelled --> [*]
```

## Policy knobs (Settings → Enrollment / Payments)

- **Seat hold** — off: no enrollment row until payment lands (order-only row).
- **Link expiry + grace** — overdue when grace passes and order is unpaid.
- **Auto drop** — release seat after grace, or keep until hard backstop.
- **Regeneration** — allowed + max count per order.
- **Partial payments** — ignore or record partials until full amount.
- **Manual mark paid** — admin-only escape hatch for off-platform transfers.

## Guardrails

- Secrets are write-only; GET returns `…Configured` booleans.
- Only `rzp_test_…` keys accepted until live KYC is done.
- Webhooks verify HMAC over the **raw** body and enforce a replay window.
- Tools never confirm money from chat text; only webhook truth counts.
