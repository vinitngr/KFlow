# Sending messages (our flow)

> **Send template is verified (2026-12-21); text/media are still TBD.**
>
> The template send wire contract is recorded in
> [`discovery-log.md`](./discovery-log.md) and implemented in
> `packages/kipps-client` as `client.messages.send_template(...)`. Course launch
> notifications use that verified method through `send_course_launch(...)`.
> The generic internal endpoint below is still a proposed contract. Do not invent Kipps' request or response JSON
> for text or media.

## Who sends

KFlow never talks to WhatsApp directly. KFlow asks Kipps to send. All sends are
server-side and use the Kipps API token.

## Our flow

```
Admin UI / tool / broadcast
        │
        ▼
POST /api/kipps/messages          (our endpoint)
        │
        ▼
validate + auth + idempotency
        │
        ▼
KippsClient.send_template (implemented) / send_text (TBD)
        │
        ▼
Kipps API                    (template paths verified; text/media TBD)
        │
        ▼
WhatsApp
```

The Kipps adapter lives in `packages/kipps-client/` and is called by the FastAPI
API. No dashboard component and no route may call Kipps directly.

## Verified Kipps template send (2026-12-21)

| Method | Path | Request fields |
| --- | --- | --- |
| `POST` | `/integrations/external/whatsapp/send-template/` | `agent_uuid`, `to`, `template_name`, `parameters`, `conversation_id`, `template_components` |
| `POST` | `/integrations/whatsapp-agent/send-template/` | Same fields plus `whatsapp_number` |

Response: `200 OK` JSON object with dynamic string key/value pairs. Auth and
base URL reuse the verified Kipps client config (`Authorization: Api-Key`,
`https://backend.kipps.ai`). Swagger does not state required/optional flags;
our client requires `agent_uuid`, `to`, `template_name` and omits unset
optional fields. Per [`../../kipps-config/BUGS.md`](../../kipps-config/BUGS.md),
use the agent endpoint with JSON, explicit `whatsapp_number`, and Meta-formatted
`template_components` array until the external endpoint parser is fixed.

See [`client-api.md`](./client-api.md#verified-send-template-2026-12-21) for the
client call and model details.

## Course launch from demand

An admin may select verified demand learners when publishing a course or later
from its demand topic. `POST /api/admin/courses/{course_id}/launch` takes
`idempotencyKey`, `entryIds` and `earlyBirdUntil`. The API fills the five body variables of the
approved `course_launch` template with the learner name, requested topic,
course title, current price, and early-bird date. Its image header uses the
uploaded course banner at `KFLOW_API_PUBLIC_URL`; that URL must be public HTTPS.

Each selected entry is claimed in `course_launch_deliveries` before the Kipps
call. Accepted requests are skipped on subsequent clicks. A network error has
unknown delivery state and is shown as `uncertain` for manual review. Sends
run synchronously for the selected recipients; no campaign queue is involved.

## Automatic learner updates

Settings → Notifications controls the events that currently have both a local
template and a concrete API transition: payment received, failed, replacement
link after expiry, refund received, approved, declined, and
batch switch confirmed. The API checks the workspace setting after a newly
committed transition and sends through the same Kipps client template endpoint.
Duplicate payment webhooks and refund commands do not trigger another send.
Kipps has no verified idempotency field, so a process interruption between
committing the event and calling Kipps can leave an update unsent. An API
acceptance is not proof of WhatsApp delivery.

Other local template definitions do not yet imply automatic sends. In
particular, `enrolment_confirmed` requires a receipt PDF header that KFlow does
not generate, and no local template describes a completed refund. Reminder
templates need a scheduler and a one-send-per-session claim before an admin
switch can safely enable them. Internal escalation pickup does not establish
that a teammate joined the Kipps conversation. The `refund_need_info` template
needs a separate learner-facing question; the current review note is internal.

## Text or template?

This is our product decision, not a claim about Kipps' API.

| Situation | Use |
| --- | --- |
| Reply inside an active conversation | text |
| Business-initiated message / broadcast | template |
| Status update outside an active thread | template |
| One-off answer right after the learner messages | text |
| Invoice/certificate/syllabus file | media (via Kipps, TBD) |
| Urgent, learner prefers a call | voice call (TBD), then text fallback |

WhatsApp generally requires an approved template for business-initiated
messages. Confirm how Kipps enforces this before relying on it.

## Our internal endpoint

`POST /api/kipps/messages`

This is **our** API. It is used by the admin panel, broadcasts, and tools. It is
not Kipps' API.

### Auth

Server-side credential (`KIPPS_TOOL_KEY` / HMAC). See
[`authentication.md`](./authentication.md).

### Request — text

```json
{
  "to": "+919812345678",
  "kind": "text",
  "text": "Hi Rohan, your refund is approved and processing.",
  "conversationId": "CH-2101",
  "idempotencyKey": "chat:CH-2101:msg_01"
}
```

### Request — template

```json
{
  "to": "+919812345678",
  "kind": "template",
  "template": {
    "name": "refund_status_update",
    "language": "en",
    "variables": ["Rohan", "RFD-1042", "₹6,499"]
  },
  "conversationId": "CH-2101",
  "idempotencyKey": "refund:RFD-1042:processing"
}
```

| Field | Required | Notes |
| --- | --- | --- |
| `to` | yes | WhatsApp number |
| `kind` | yes | `text` or `template` |
| `text` | for text | Message body |
| `template.name` | for template | Approved template name |
| `template.language` | for template | Template language code |
| `template.variables` | no | Positional body variables |
| `conversationId` | no | Link the message to a KFlow chat |
| `idempotencyKey` | strongly recommended | Prevent duplicate sends |

### Success response (our envelope)

```json
{
  "ok": true,
  "requestId": "req_...",
  "message": {
    "accepted": true,
    "reference": "provider-reference-if-any",
    "conversationId": "CH-2101"
  }
}
```

`accepted` means KFlow successfully handed the request to Kipps. It does **not**
mean delivered. Delivery status comes from Kipps events (shape TBD).

### Error response (our envelope)

```json
{
  "ok": false,
  "error": {
    "code": "CONFIG_ERROR",
    "message": "Kipps API token is missing. Set KIPPS_API_TOKEN.",
    "requestId": "req_..."
  }
}
```

## What we need from Kipps to send

Record the answers in [`discovery-log.md`](./discovery-log.md).

1. Send endpoint: method and full path for text/media.
2. Text message body and response.
3. Canonical template `parameters`/`template_components` encoding, required vs
   optional flags, and a real response example (endpoint paths/fields are
   verified; live `template_components` array workaround is in `BUGS.md`).
4. Whether templates are managed in Kipps, Meta, or both.
5. How the workspace and sender phone number are identified.
6. Required/optional headers.
7. Response fields we can store (provider message id, status, conversation id).
8. Error envelope and codes.
9. Idempotency support and header name.
10. Rate limits and retry guidance.
11. Media send contract (link vs upload).
12. Delivery status events.

## Until Kipps confirms

- Do not write an adapter with guessed paths or payloads for text/media.
- The template adapter now exists in `packages/kipps-client`; do not wire it
  into our send endpoint until the internal contract is ready.
- The send endpoint can exist behind a feature flag and return
  `CONFIG_ERROR` / "not configured" for outbound calls.
- Tests use a fake transport, not invented Kipps JSON.
- UI copy should say "Kipps integration pending" rather than pretending a send
  succeeded.

## Idempotency (our requirement)

Suggested keys:

| Action | Key |
| --- | --- |
| Refund status update | `refund:<refundId>:<status>` |
| Broadcast | `broadcast:<groupId>:<timestamp>` |
| Admin reply | `chat:<chatId>:<clientMessageId>` |
| Voice fallback | `call:<callId>:fallback` |

Whether Kipps dedupes on the key is TBD. If it does not, KFlow must keep its own
sent log.

## Safety

- Do not include full card numbers, tokens, or secrets in messages.
- Use first names and the minimum necessary order/refund detail.
- Respect opt-outs and WhatsApp policy.
- Never expose the Kipps token or raw upstream errors to the learner.
