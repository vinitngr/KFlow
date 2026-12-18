# Refund policy (paste into the Kipps KB / system prompt)

Static policy text for the agent to explain. Settings in KFlow are authoritative;
the tool records claims for review even when policy checks fail.
Refresh this doc when the admin changes Settings → Refund policy.

Current defaults (from `apps/api` settings):

- Refund window: **7 days** from payment by default; later claims need review.
- Progress limit: auto-check refuses past **20%** course progress.
- High-value gate: claims above **₹10,000** (or without payment proof) go to
  Needs review — a person decides.
- Auto-check threshold: **85%** is advisory. Identity and payment proof still
  need a person to verify them; the score never authorizes a payout.
- Processing time: about **5 days** to settle.
- Partial refunds: **not** allowed by default.
- Proof of payment: **required** — no proof means Needs review.

How the agent should answer:
- Quote the rules in simple words ("7-day window", "under 20% progress").
- If the learner wants a refund, collect the order/course and reason, then call
  `create_refund_request`. NEVER declare an amount, approval, or settlement
  date — the status tool's answer is the truth.
