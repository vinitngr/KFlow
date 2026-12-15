# Inbound events (Kipps → KFlow)

> **Our endpoint is defined. Kipps' event payloads are TBD.**
>
> This file does not invent Kipps' webhook JSON. It defines the endpoint we own,
> the internal events we need, and the questions to ask Kipps. Verified Kipps
> payload models live in `packages/kipps-client/schemas/`; our ack and internal
> event shapes live in `apps/api/src/kflow_api/schemas/`.

## Endpoint (ours)

```http
POST /api/kipps/events
```

Served by the FastAPI app in `apps/api` (router file name TBD). The dashboard
does not receive these events.

- Auth: HMAC with `KIPPS_WEBHOOK_SECRET` (preferred) or bearer secret. See
  [`authentication.md`](./authentication.md).
- Respond **fast** with `2xx` after validating and queueing/recording. Do not do
  slow work inline.
- A non-`2xx` response is intended to tell Kipps to retry. **Confirm Kipps'
  actual retry policy before relying on this.**
- The handler must be idempotent.

## Our acknowledgement (ours)

```json
{
  "ok": true,
  "received": true,
  "requestId": "req_..."
}
```

HTTP `202 Accepted` is appropriate when the event is stored for async handling.

## Auth headers (ours, proposed)

```http
x-kipps-signature: sha256=<hex>
x-kipps-timestamp: 1764686400000
x-kipps-event-id: evt_...
```

- `x-kipps-event-id` is our proposed idempotency key.
- If Kipps already has its own event id/signature scheme, we adapt to it.

## Internal event model (ours)

Kipps' wire payloads will be mapped into these internal events. This is **our**
vocabulary, not a claim about Kipps' event names.

| Internal event | Why we need it | Required data (ours) |
| --- | --- | --- |
| `message.received` | Create/update a conversation, run AI or show to team | conversation ref, sender, message text/type, timestamp |
| `message.status` | Show accepted/sent/delivered/read/failed | message ref, status, timestamp, error? |
| `conversation.assigned` | Reflect team ownership | conversation ref, assignee, timestamp |
| `conversation.closed` | Mark resolved | conversation ref, timestamp, reason? |
| `call.completed` | File call summary/transcript on the chat | call ref, conversation ref, duration, outcome, transcript? |
| `template.status` | Know if a template is approved/rejected | template name, language, status, reason? |

If Kipps sends an event we do not recognize, store it raw and ignore it for
business logic. Do not crash the endpoint.

## Example: our normalized event (not Kipps' wire format)

This is what KFlow stores internally after mapping. It is **not** what Kipps
must send.

```json
{
  "id": "evt_01J...",
  "type": "message.received",
  "occurredAt": "2025-12-02T10:15:00.000Z",
  "conversationRef": "CH-2101",
  "contact": { "phone": "+91..." },
  "message": {
    "direction": "inbound",
    "kind": "text",
    "text": "My refund is still not processed."
  },
  "raw": { "note": "original Kipps payload stored once its shape is known" }
}
```

## What we need from Kipps

1. Event names and meanings.
2. Full payload examples for each event.
3. Signature scheme and replay protection.
4. Event id / idempotency key.
5. Retry policy (how many, how long, what counts as success).
6. Ordering guarantees (per conversation? global?).
7. Whether events can be replayed manually.
8. How to verify a webhook during setup.
9. Delivery status values and failure reasons.
10. Voice call lifecycle and transcript delivery.
11. Template status events.
12. Sandbox event tooling.

Record answers in [`discovery-log.md`](./discovery-log.md).

## Handling rules (ours)

- Verify auth before parsing.
- Read the raw body once; verify the signature over the raw bytes.
- Deduplicate by event id.
- Store the raw payload for replay/debugging (redacted where needed).
- Map to the internal event model.
- Update conversations/messages/logs in the store.
- Return `2xx` even for unknown event types (after storing), so Kipps does not
  retry forever.
- Return `4xx` only for auth/parse failures.
- Return `5xx` only when we want a retry (transient storage failure).

## Security

- Never trust the event body before signature verification.
- Do not log full message bodies by default.
- Keep `KIPPS_WEBHOOK_SECRET` server-only.
- Bound payload size and reject oversized bodies.

## Status

| Item | Status |
| --- | --- |
| Endpoint path | ours, defined |
| Auth scheme | ours, proposed |
| Internal event model | ours, defined |
| Kipps event names/payloads | **TBD** |
| Retry/ordering semantics | **TBD** |
| Delivery status values | **TBD** |
| Voice events | **TBD** |
