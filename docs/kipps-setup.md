# Kipps setup

How we configure the Kipps side of the integration. This page is **ours**: it
describes what we hand to Kipps and what we need back. It does not invent
Kipps' dashboard, API, or payload shapes.

> Anything that depends on Kipps' product (where to paste the prompt, how to
> upload function JSON, how templates are approved) is **TBD** until Kipps
> confirms it. Record answers in
> [`kipps/discovery-log.md`](./kipps/discovery-log.md).

## What lives in `kipps-config/`

The repo folder `kipps-config/` holds the artifacts we own and hand to Kipps.

| Artifact | Purpose | Status |
| --- | --- | --- |
| System prompt | Kipps' conversational instructions for this workspace | `kipps-config/PROMPT_PROD.md` (production); prepend `kipps-config/PROMPT_DEV.md` for development |
| Prompt variables | Documents the `<debug_variables>` block, what each value means, and the fallback rules | `kipps-config/prompt-variables.md` (verified 2026-12-18) |
| Tool definitions (`tools/`) | OpenAI-style function JSON with descriptions, input schemas, and the KFlow route reference for each tool | Draft: `search_courses.json`, `get_course.json`, `join_waitlist.json`, and the rest of `kipps-config/tools/` |
| Template texts | Approved WhatsApp templates and their variables | Draft in `templates/templates.json` |
| KB docs | Knowledge base content Kipps can answer from | `kipps-config/kb/`: 8 content docs + `00-index.md` (attach all 8; see [`kb/00-index.md`](../kipps-config/kb/00-index.md)) |

Kipps injects these contact/conversation values into the **agent prompt only**:

```text
<debug_variables>
phone_number: {{phone_number}}
name: {{first_name}} {{last_name}}
email: {{email}}
source: {{source}}
tags: {{tags}}
</debug_variables>
```

The agent reads the rendered `phone_number` and passes it explicitly as the
`phone` tool argument. This is **not** header interpolation: a header configured
as `X-Phone-Number: {{phone_number}}` arrives literally, and Kipps does not
auto-fill tool arguments. See
[`../kipps-config/prompt-variables.md`](../kipps-config/prompt-variables.md) for
availability/fallback rules and the tool mapping.

The tool files in `kipps-config/tools/` are our agent-facing definitions; each
one carries an `x-kflow` block with the backend `https://kflowb.orcn.dev`
route and the intended `{ "ok": true, "result": "..." }` text response shape.
The API endpoints still need the matching text-first responses and search
filters implemented.

The tool definitions must match [`kipps/tools-api.md`](./kipps/tools-api.md)
and [`tool-contracts.md`](./tool-contracts.md). If they drift, the manifest is
wrong.

## Setup sequence (planned)

1. **Deploy the KFlow API** and confirm the public base URL. The API is not
   built yet.
2. **Configure our inbound auth** (`KIPPS_TOOL_KEY`,
   `KIPPS_WEBHOOK_SECRET`) and give the credentials to Kipps through a secure
   channel. See [`kipps/authentication.md`](./kipps/authentication.md).
3. **Point Kipps at our endpoints** (`/api/kipps/tools`,
   `/api/kipps/events`). How Kipps stores this is **TBD**.
4. **Load the tool manifest / function JSON** into Kipps. Format and import
   method **TBD**.
5. **Load the system prompt** (`kipps-config/PROMPT_PROD.md`, or prepend the
   `kipps-config/PROMPT_DEV.md` overlay for a test workspace) and the KB docs.
   Format **TBD**.
6. **Submit templates** for approval. Whether approval happens in Kipps, Meta,
   or both is **TBD**.
7. **Configure outbound** (`KIPPS_API_TOKEN`, base URL) once Kipps provides
   their API contract.
8. **Run the first-hour test** (below).

## Verify the connection with the ping tool

The first tool to wire on the Kipps side — it confirms reachability, auth, and
shows exactly what Kipps sends on a tool call.

| Setting | Value |
| --- | --- |
| Method | `POST` |
| URL | `{public API URL}/api/tools/ping` — e.g. `https://kflowb.orcn.dev/api/tools/ping` |
| Header | `Authorization: Bearer <KFlow API key>` (or `X-API-Key: <key>`) — create the key in Dashboard → Settings → Integrations |
| Header | `Content-Type: application/json` |
| Body | optional; `{"message": "ping", "source": "kipps"}`. Extra JSON fields are echoed back. |

The response includes the **organization the key belongs to** (DB lookup, not
hardcoded), the **conversation identity** (phone + where it came from), and the
**redacted headers + body** Kipps sent.

Kipps injects the learner's WhatsApp number into the **agent prompt**
(`phone_number`), not into API Function headers or tool arguments. The ping only
shows what arrives on the HTTP request, so it cannot verify the prompt path. Use
the Kipps WhatsApp logs
(`https://app.kipps.ai/whatsapp-logs/?phone=<number>`, with the test number) to
confirm the rendered prompt contains real values, not literal placeholders. In
development the same endpoints still accept a `?phone=` query parameter or a
`phone` body field so tools can be exercised outside Kipps; `X-Phone-Number` is
still honoured when present.

## First-hour test (planned)

A script in `scripts/` will exercise the integration end to end. It does not
exist yet.

1. Health check: `GET /api/kipps/health` reports config presence.
2. Manifest: `GET /api/kipps/tools` returns the registered tools.
3. Auth: a request with a bad key/HMAC gets `401`.
4. A read-only tool call (`lookup_order`) returns a real record.
5. A write tool (`create_refund_request`) creates one claim; a retry with the
   same idempotency key does not create a second.
6. An event is accepted, deduped, and stored.
7. A send request returns `CONFIG_ERROR` or a verified success once the
   outbound client exists.

Do not fake a successful outbound send before Kipps' API is confirmed.

## What we give Kipps

- Public API base URL (TBD per environment).
- Inbound credentials / signing scheme.
- Tool manifest and descriptions.
- System prompt (`kipps-config/PROMPT_PROD.md`) and prompt-variable rules
  (`kipps-config/prompt-variables.md`).
- Example tool requests/responses from our contract.
- Event expectations (our internal model; Kipps' payload stays TBD).
- Template names and variable lists, once written.

## What we need from Kipps

Linked from [`kipps/README.md`](./kipps/README.md#information-we-need-from-kipps):

- Sandbox and production base URLs.
- How to register/point a webhook.
- How to load the system prompt, function JSON, and KB docs.
- Template approval flow.
- Outbound API auth, send endpoints, errors, and rate limits.
- Event names, payloads, signature, and retries.
- Confirmation of prompt-variable availability and formats (`email`, `source`,
  `tags`) for every contact.

Record every confirmed answer in
[`kipps/discovery-log.md`](./kipps/discovery-log.md) with the date and source
before changing code or contracts.

## Guardrails

- No real tokens, phone numbers, or customer data in `kipps-config/`.
- No invented Kipps endpoints or payloads.
- Do not present WhatsApp Cloud API shapes as Kipps' API.
- Keep the dashboard out of this loop; only the API talks to Kipps.
