# Refund policy (paste into the Kipps KB / system prompt)

Static policy text for the agent to EXPLAIN. The agent never decides
refundability — `create_refund_request` checks the real policy on the backend.
Refresh this doc when the admin changes Settings → Refund policy.

Current defaults (from `apps/api` settings):

- Refund window: **7 days** from purchase.
- Progress limit: auto-check refuses past **20%** course progress.
- High-value gate: claims above **₹10,000** (or without payment proof) go to
  Needs review — a person decides.
- Auto-check threshold: **85%** — at or above, the claim is pre-verified and
  waits for one-click approval.
- Processing time: about **5 days** to settle.
- Partial refunds: **not** allowed by default.
- Proof of payment: **required** — no proof means Needs review.

How the agent should answer:
- Quote the rules in simple words ("7-day window", "under 20% progress").
- If the learner wants a refund, collect the order/course and reason, then call
  `create_refund_request`. NEVER declare an amount, approval, or settlement
  date — the status tool's answer is the truth.
