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
| System prompt | Kipps' conversational instructions for this workspace | TBD |
| Tool definitions (`tools/`) | OpenAI-style function JSON with descriptions, input schemas, and the KFlow route reference for each tool | Draft: `search_courses.json`, `get_course.json`, `join_waitlist.json` |
| Template texts | Approved WhatsApp templates and their variables | Draft in `templates/templates.json` |
| KB docs | Knowledge base content Kipps can answer from | TBD |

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
5. **Load the system prompt** and KB docs. Format **TBD**.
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

When Kipps is configured to pass the learner's WhatsApp number (e.g. an
`X-Phone-Number` header), the ping shows its exact header name and value —
that is how the identity contract gets verified in
[`kipps/discovery-log.md`](./kipps/discovery-log.md). In development the same
endpoints accept a `?phone=` query parameter or a `phone` body field so tools
can be exercised outside Kipps.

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

Record every confirmed answer in
[`kipps/discovery-log.md`](./kipps/discovery-log.md) with the date and source
before changing code or contracts.

## Guardrails

- No real tokens, phone numbers, or customer data in `kipps-config/`.
- No invented Kipps endpoints or payloads.
- Do not present WhatsApp Cloud API shapes as Kipps' API.
- Keep the dashboard out of this loop; only the API talks to Kipps.
