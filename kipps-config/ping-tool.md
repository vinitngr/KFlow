# `ping` tool — what Kipps actually sends

Recorded from the first real Kipps tool call (2026-12-16, ping through the
production tunnel). Canonical home for verified Kipps facts is
`docs/kipps/discovery-log.md`; this file is the copy kept next to the
artifacts we hand to Kipps.

## How the tool is configured in Kipps

| Setting | Value |
| --- | --- |
| Method | `POST` |
| URL | `{public API URL}/api/tools/ping` |
| Headers | `Authorization: Bearer <KFlow API key>`, `Content-Type: application/json` |
| Body | `{"message": "...", "source": "whatsapp"}` |

## Observed request from Kipps (IPs redacted)

- `user-agent: python-requests/2.32.5`, `content-type: application/json`, `accept: */*`
- **No learner-phone header of any name** — `identity.phone` was `None`.
- Body: `{"message": "...", "source": "whatsapp"}` — nothing else.
- Tracing only: `sentry-trace`, `baggage` (Sentry), `cf-*` and
  `x-forwarded-*` (Cloudflare), `x-forwarded-proto: https`.

## Open question: learner identity

Kipps' tool call carries **no WhatsApp number**, so phone-locked tools cannot
identify the learner yet. Options:

1. **Tool argument (recommended):** when configuring a tool in Kipps, map the
   conversation's WhatsApp number into a `phone` body field — the agent knows
   the number of the chat it is serving. KFlow already parses `phone`; one
   policy flip is needed so production accepts it (the API key already
   authenticates the caller).
2. **Kipps-side header:** ask Kipps whether a per-conversation header can be
   injected; KFlow already honours `X-Phone-Number` when present.

Ping showed no header, so **option 1 is the decision (2026-12-16)**: production
accepts the `phone` argument; `X-Phone-Number` still wins when present, and a
header/argument mismatch is rejected.
