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

## Follow-up test (2026-12-17): dynamic placeholders

- **Headers do not interpolate variables.** `X-Phone-Number: {{phone_number}}`
  arrived literally as `{{phone_number}}` (PHP-style/Kipps placeholders are not
  substituted in API Function headers). Header values are static.
- **Attributes are AI-filled.** A `Phone` attribute arrived in the body only
  after the agent asked the user for their phone number. Kipps does not inject
  the WhatsApp session phone into API Function calls.
- KFlow now ignores unresolved `{{...}}` phone header/body values defensively.
- Decision: use Kipps built-in **Assign to Human Agent** for escalation;
  keep demand/waitlist anonymous (phone optional); ask for identity only on
  money/account actions (attribute `phone`, lowercase) or via order id/email.
