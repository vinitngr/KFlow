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

## Learner identity — resolved for agent calls (2026-12-18)

Kipps injects contact/conversation values into the **agent prompt only** via
`<debug_variables>`: `phone_number`, `first_name`, `last_name`, `email`,
`source`, `tags`. The agent reads the rendered phone and passes it explicitly
in the tool's `phone` argument. Details and fallback rules:
[`prompt-variables.md`](./prompt-variables.md).

This does **not** change the HTTP contract:

- API Function headers are still static; `{{phone_number}}` in a header arrives
  literally.
- Kipps does not auto-fill tool arguments; the agent must send `phone`.
- `ping` still cannot prove the prompt path because those values never reach the
  HTTP request. Use the Kipps conversation log to inspect the rendered prompt.

Decision: the agent prompt is the production source of the conversation phone
for agent-driven calls. KFlow still accepts `X-Phone-Number` when present and
rejects a header/argument mismatch.

Historical options (before prompt variables were found):

1. **Tool argument (chosen):** map the conversation number into a `phone` body
   field. The agent now takes that value from the prompt.
2. **Kipps-side header:** still not supported; headers do not interpolate.

## Follow-up test (2026-12-17): dynamic placeholders

- **Headers do not interpolate variables.** `X-Phone-Number: {{phone_number}}`
  arrived literally as `{{phone_number}}` (PHP-style/Kipps placeholders are not
  substituted in API Function headers). Header values are static.
- **Attributes are AI-filled.** A `Phone` attribute arrived in the body only
  after the agent asked the user for their phone number. Kipps does not inject
  the WhatsApp session phone into API Function headers or attributes
  automatically. (The prompt path was confirmed separately on 2026-12-18.)
- KFlow now ignores unresolved `{{...}}` phone header/body values defensively.
- Decision: use Kipps built-in **Assign to Human Agent** for escalation;
  keep demand/waitlist anonymous (phone optional); ask for identity only on
  money/account actions (attribute `phone`, lowercase) or via order id/email.
  With prompt variables, the agent can use `phone_number` directly instead of
  asking first; see [`prompt-variables.md`](./prompt-variables.md).
