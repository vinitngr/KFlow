# Authentication

Two independent directions. One is ours to define, the other is Kipps' to tell
us.

| Direction | Credential | Status |
| --- | --- | --- |
| Kipps → KFlow tools | hashed KFlow API key (`kflow_live_…`) | implemented (`Authorization: Bearer` or `X-API-Key`) |
| Kipps → KFlow events | `KIPPS_WEBHOOK_SECRET` (design proposal) | event receiver not wired; payload/signature TBD |
| KFlow → Kipps | `KIPPS_API_TOKEN` | contacts/tags mirror implemented; outbound send auth **TBD** |

## Inbound: Kipps → KFlow (our side)

Every tool request is authenticated **before** the body is treated as business
input. The live implementation uses **hashed API keys** created in Settings →
Integrations (`kflow_live_…`, stored as SHA-256; `KIPPS_TOOL_KEY` seeds the
first key on boot when no key exists yet).

### Option A — shared API key (live)

```http
POST /api/tools/ping
Authorization: Bearer <kflow_live_...>
content-type: application/json
```

`X-API-Key: <key>` is accepted as an alternative. Comparison is constant-time
via hash lookup against active keys.

### Option B — HMAC signature (design proposal, not the active verifier)

```http
POST /api/kipps/tools
x-kipps-signature: sha256=<hex>
x-kipps-timestamp: 1764686400000
content-type: application/json
```

Canonical string:

```
${timestamp}.${rawBody}
```

- `timestamp` is Unix **milliseconds**, sent in `x-kipps-timestamp`.
- `rawBody` is the exact UTF-8 request body, before JSON parsing.
- Signature = `hex(HMAC-SHA256(secret, canonical))`.
- Secret for tools is `KIPPS_TOOL_KEY`; for events it is
  `KIPPS_WEBHOOK_SECRET`.
- The signature may be `sha256=<hex>` or bare `<hex>`.
- Replay window: **±5 minutes**.

Node example for the Kipps side (our proposed scheme):

```ts
import { createHmac } from "node:crypto";

const body = JSON.stringify(payload);
const timestamp = Date.now().toString();
const signature = createHmac("sha256", process.env.KIPPS_TOOL_KEY!)
  .update(`${timestamp}.${body}`)
  .digest("hex");

await fetch(`${KFLOW_URL}/api/kipps/tools`, {
  method: "POST",
  headers: {
    "content-type": "application/json",
    "x-kipps-signature": `sha256=${signature}`,
    "x-kipps-timestamp": timestamp,
  },
  body,
});
```

**This is our proposal.** Whether Kipps can send this exact scheme is TBD. If
Kipps already has a signing scheme, we adapt our verifier; we do not ask Kipps
to copy ours blindly.

### Local development only

The current API does not read a Kipps key-less auth flag; create a key in
Settings → Integrations (or set `KIPPS_TOOL_KEY` before first boot) and send
it as `Authorization: Bearer <key>` or `X-API-Key: <key>`. Never ship a
production deployment without inbound auth.

## Outbound: KFlow → Kipps (Kipps side, TBD)

What we know:

- We have a Kipps API token.
- Calls happen from the KFlow server only.
- The token must never reach the browser (`NEXT_PUBLIC_` is forbidden).

What we **do not** know yet:

- Header name and format (bearer, `x-api-key`, query, signed request, …).
- Whether a workspace id or phone number id is required, and where.
- Token lifetime, scopes, and rotation process.
- Rate limits and idempotency support.

Do not write an outbound auth implementation until Kipps confirms the above.
Our config can already store `KIPPS_API_TOKEN` server-side; that is safe.

See [`client-api.md`](./client-api.md) and
[`discovery-log.md`](./discovery-log.md).

## Failure responses (our side)

Missing/invalid credentials:

```http
HTTP/1.1 401 Unauthorized
content-type: application/json

{
  "ok": false,
  "error": {
    "code": "UNAUTHORIZED",
    "message": "Invalid Kipps tool credentials",
    "requestId": "req_..."
  }
}
```

Missing server configuration:

```http
HTTP/1.1 503 Service Unavailable

{
  "ok": false,
  "error": {
    "code": "CONFIG_ERROR",
    "message": "Kipps tool credentials are not configured. Set KIPPS_TOOL_KEY on the server.",
    "requestId": "req_..."
  }
}
```

## Key rotation (our side)

The tool key is stored **hash-only in the DB** (`api_keys`) once a row exists,
and can be rotated from Settings → Integrations: create a new key, hand it to
Kipps, verify traffic, revoke the old one. `KIPPS_TOOL_KEY` in the environment
still works as a fallback/bootstrap and is seeded into the DB on first boot.

1. Accept the new key alongside the old one for a short window.
2. Update Kipps configuration.
3. Verify traffic, then revoke the old key.
4. Rotate `KIPPS_API_TOKEN` separately; it only affects outbound calls.

Never log keys, signatures, or full authorization headers. The logger redacts
`authorization`, `token`, `apiToken`, `apiKey`, `password`, `secret`,
`toolKey`, and `webhookSecret`.

## Checklist

- [ ] Constant-time comparison.
- [ ] Signature verified over the raw body, not re-serialized JSON.
- [ ] Timestamp required and inside the replay window.
- [ ] Auth checked before schema validation and business logic.
- [ ] Production ignores the insecure dev flag.
- [ ] Errors do not reveal which credential was wrong.
- [ ] No outbound Kipps auth is invented before Kipps confirms it.
