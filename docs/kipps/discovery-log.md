# Kipps discovery log

The single place to record what we learn about Kipps' API. Update this **before**
changing the client or any contract doc.

## Rules

1. A fact is `verified` only when it comes from Kipps documentation, a Kipps
   engineer, or a real sandbox response we captured.
2. Anything else is `TBD` or `assumed`. Never silently promote an assumption.
3. Every verified entry needs: date, source, and the doc that was updated.
4. Do not paste real tokens, phone numbers, or customer data. Redact.
5. When a fact changes, mark the old row `deprecated` and add a new one.

## Status legend

| Status | Meaning |
| --- | --- |
| `verified` | Confirmed by Kipps or a real sandbox response |
| `assumed` | Our working assumption; not confirmed |
| `TBD` | Unknown; do not implement |
| `deprecated` | Was true, no longer |

## What we know (from the user)

These are the only confirmed facts about the integration:

| # | Fact | Source | Date |
| --- | --- | --- | --- |
| 1 | Kipps owns WhatsApp + conversational AI | user | 2026-12-14 |
| 2 | Kipps has its own API | user | 2026-12-14 |
| 3 | Kipps calls our tools as an intermediate AI layer | user | 2026-12-14 |
| 4 | We expose our own endpoint; Kipps passes a credential in a header | user | 2026-12-14 |
| 5 | We have a Kipps API token to call Kipps | user | 2026-12-14 |
| 6 | Single organisation, no multi-tenancy | user | 2026-12-14 |
| 7 | Kipps injects contact/conversation values into the **agent prompt** via `<debug_variables>`: `phone_number`, `first_name`, `last_name`, `email`, `source`, `tags`. This works in agent instructions only; it does not populate API Function headers or tool arguments | user + Kipps WhatsApp logs | 2026-12-18 |

Everything below is **not** confirmed unless a row says `verified`.

## Open questions / TBD

| # | Area | Question | Status |
| --- | --- | --- | --- |
| 1 | Base URL | Sandbox and production origins | TBD |
| 2 | Versioning | Path/header/date versioning | TBD |
| 3 | Auth | Token header, scopes, expiry, rotation | TBD |
| 4 | Workspace | How workspace is identified | TBD |
| 5 | Sender | How phone number id is identified — learner identity is now available in the agent prompt (`phone_number`); sender/workspace id is still TBD (ping showed no header at all; see `kipps-config/ping-tool.md`) | TBD |
| 6 | Send text | Method, path, body, response | TBD |
| 7 | Send template | Endpoints, request fields, response shape | verified 2026-12-21 from user-provided API docs (required/optional flags not stated) |
| 8 | Send media | Link vs upload, kinds, limits | TBD |
| 9 | Idempotency | Header/field and retention | TBD |
| 10 | Errors | Envelope, codes, retryable set | TBD |
| 11 | Rate limits | Limits, headers, backoff | TBD |
| 12 | Conversations | List/get/mark-read | TBD |
| 13 | Voice | Place call + lifecycle | TBD |
| 14 | Events | Names, payloads, signature, retries | TBD |
| 15 | Templates | Who creates/approves | TBD |
| 16 | Delivery status | Values and source | TBD |
| 17 | Tool calls | What Kipps sends on tool calls — headers (incl. the learner-phone header name), body fields. Prompt variables now give the agent the learner phone, but HTTP headers/body are still unverified. Discoverable via `POST /api/tools/ping` | partially verified (prompt path 2026-12-18; HTTP path still TBD) |
| 18 | Contacts | List/search contacts, look up by phone, create, update (tags full-array replace), source values, error envelope for contacts API | verified from user-provided API reference + live smoke (2026-12-16) |
| 19 | Kipps UI functions | Does Kipps expose built-in Tag Contact / Assign to Human Agent / Notify Team / campaign tag triggers? Visible in UI, but API/webhook behaviour is unknown | partially verified from user-provided UI screenshots (2026-12-17) — see "Verified Kipps UI capabilities" |
| 20 | Events | Does a Kipps Tag Contact call or campaign tag trigger emit a webhook/event to KFlow, or can a campaign call an API Function? | TBD |
| 21 | Assignees | How do we map a KFlow team member to a Kipps assignee (`{id, name}`, no email)? Can assignment be set via API/flow? | TBD |
| 22 | Prompt variables | Are `email`, `source`, and `tags` always present? What exact formats (tags list vs CSV, source enum) and when are they blank? | partially verified: names + injection point from user (2026-12-18); availability/format TBD |

## Verified endpoints

| Date | Area | Method + path | What we learned | Source | Doc updated |
| --- | --- | --- | --- | --- | --- |
| 2026-12-16 | Tool calls (inbound) | `POST /api/tools/ping` | Kipps sends **no learner-phone header**; body is `{message, source}` only; remaining headers are tracing (sentry-trace, baggage, cf-*, x-forwarded-*). Learner identity must arrive as a tool argument or a Kipps-side header (resolved for agent calls via prompt variables on 2026-12-18 — see below) | real Kipps tool call via ping | `kipps-config/ping-tool.md`, `tools-catalog.md` |
| 2026-12-17 | Tool calls (inbound) | `POST /api/tools/ping` | API Function header values are static: `{{phone_number}}` arrives literally. Attributes are AI-extracted: a `Phone` attribute only arrived after the agent asked the user; session phone is not injected into API Function headers or attributes automatically. `{{...}}` placeholders are ignored by KFlow identity resolution. (Prompt injection confirmed separately 2026-12-18.) | live ping via Kipps with header `X-Phone-Number: {{phone_number}}` and `Phone` attribute | `kipps-config/ping-tool.md` |
| 2026-12-18 | Agent prompt | Kipps agent instructions | `<debug_variables>` renders `{{phone_number}}`, `{{first_name}}`, `{{last_name}}`, `{{email}}`, `{{source}}`, `{{tags}}` with contact/conversation values. This is agent-instructions only: Kipps does not interpolate API Function headers or auto-fill tool arguments. The agent reads the prompt value and passes `phone` explicitly. | user-confirmed Kipps prompt + [WhatsApp logs](https://app.kipps.ai/whatsapp-logs/) | `kipps-config/prompt-variables.md`, `kipps-config/PROMPT_PROD.md`, `docs/kipps-setup.md`, `kipps-config/tools/*.json` |
| 2026-12-18 | WhatsApp chat link | `GET https://app.kipps.ai/whatsapp-logs?phone=<number>` | Opens that learner's WhatsApp chat in Kipps when `number` is replaced with their phone | user-confirmed | `apps/api/src/kflow_api/config.py`, `docs/kipps-setup.md` |
| 2026-12-16 | Credentials | `GET /tenant/credential-test/` | Response `{ "message": "Credentials are valid." }`; auth header `Authorization: Api-Key <key>`; base URL `https://backend.kipps.ai` | user-provided Kipps API reference | `client-api.md` |
| 2026-12-16 | Contacts | `GET /api/v1/contacts/contacts/` | Paginated list; query `page`, `page_size`, `search` (phone/name/email); response `count`, `next`, `previous`, `results[]` | user-provided Kipps API reference | `client-api.md` |
| 2026-12-16 | Contacts | `GET /api/v1/contacts/view-details/{phone_number}/` | Single sparse contact object by phone; **unknown phones return HTTP 200** with `{"id": null, "email": null, "tags": [], "custom_fields": {}, "source": null}` rather than 404. `id` is nullable and must be checked before using the contact | user-provided API reference + live API call | `contacts-api.md`, `domain/tags.md` |
| 2026-12-16 | Contacts | `POST /api/v1/contacts/contacts/` | Create contact; only `phone_number` required; optional `first_name`, `last_name`, `email`, `tags`, `custom_fields`, `source`, `assignee`; returns `201` contact | user-provided Kipps API reference | `client-api.md` |
| 2026-12-16 | Contacts | `PATCH /api/v1/contacts/contacts/{id}/` | Partial update; `tags` is the **full replacement** int id array (omitting an id removes it); returns `200` contact | user-provided Kipps API reference | `client-api.md` |
| 2026-12-16 | Contact tags | `GET /api/v1/contacts/tags/` | Returns JSON array of tags (`id`, `name`, `created_at`, `updated_at`) | user-provided Kipps API reference | `client-api.md` |
| 2026-12-16 | Contact tags | `POST /api/v1/contacts/tags/` | Body `{ "name": "..." }`; returns `201` tag | user-provided Kipps API reference | `client-api.md` |
| 2026-12-16 | Contact tags | `PATCH /api/v1/contacts/tags/{id}/` | Body `{ "name": "..." }`; returns `200` tag | user-provided Kipps API reference | `client-api.md` |
| 2026-12-16 | Assignees | `GET /api/v1/contacts/contacts/assignees/` | Paginated list of `{id: uuid-string, name}` | user-provided Kipps API reference | `client-api.md` |
| 2026-12-16 | Custom fields | `GET /api/v1/contacts/custom-fields/` | List custom fields | user-provided Kipps API reference | `client-api.md` |
| 2026-12-16 | Custom fields | `POST /api/v1/contacts/custom-fields/` | Body `{name, type, options[]}`; returns `201` custom field | user-provided Kipps API reference | `client-api.md` |
| 2026-12-21 | Send template (external) | `POST /integrations/external/whatsapp/send-template/` | JSON body `agent_uuid`, `to`, `template_name`, `parameters`, `conversation_id`, `template_components`; response `200` JSON object of dynamic string key/value pairs. Swagger types `parameters` and `template_components` as strings and does not state required/optional flags. Known live issue: rejects `application/json` (see [`kipps-config/BUGS.md`](../../kipps-config/BUGS.md)). | user-provided Kipps API docs | `client-api.md`, `sending-messages.md` |
| 2026-12-21 | Send template (WhatsApp agent) | `POST /integrations/whatsapp-agent/send-template/` | Same body plus `whatsapp_number`. Known working workaround: JSON with explicit `whatsapp_number` and Meta-formatted `template_components` array (see [`kipps-config/BUGS.md`](../../kipps-config/BUGS.md)). Response `200` JSON object of dynamic string key/value pairs. | user-provided Kipps API docs + live findings in repo | `client-api.md`, `sending-messages.md` |

Auth and base URL were not restated in the send-template snippet; the client
reuses the verified contacts config (`https://backend.kipps.ai`,
`Authorization: Api-Key <KIPPS_API_TOKEN>`).

## Live verification notes (2026-12-16 smoke)

Live host differed from the reference in several places; details are in
[`../../kipps-config/BUGS.md`](../../kipps-config/BUGS.md) and [`contacts-api.md`](./contacts-api.md).
Key facts: UUID string ids, `PATCH` contact `tags` takes **tag names** (full
replacement; unknown names auto-create tags), `view-details` is sparse with
tag-name strings and returns `200` with an all-null `id` for unknown phones
(not `404`), `credential-test` returns 404, assignees return an array, and tag
`DELETE` works.

## Verified Kipps UI capabilities (2026-12-17 screenshots)

These are UI-level observations from user-provided Kipps screenshots, not API
contracts. Do not infer endpoint paths or payloads from them.

| Area | Observed | Implication / still TBD |
| --- | --- | --- |
| Agent functions | Add Function offers: API Function, CSV Function, Shopify Function, WhatsApp Function, Assign to Human Agent, Tag Contact, Send WhatsApp Notification, Google Calendar Booking, Jump to Flow, Compare Dates, Card/Voice/Text Lead Capture, Check Contact Exists, Find Contact by Field, Manage Contact | Kipps already has built-in tag and human-handoff actions; API/webhook behaviour is TBD |
| Tag Contact | Function has a name, "when should the AI call this", and fixed tags to apply (existing or new) | Static tags per function avoid an AI-invented tag soup; KFlow tag vocabulary can guide this |
| Campaign flow | Contact Trigger "Contact meets a tag or filter" supports filter rules and "Filter by Tags"; sidebar shows Outbound (Phone Call, WhatsApp Template), Notify Team, Logic & Data, Write Back | Tag-filtered campaigns exist in Kipps UI; whether a tag/assignment can call KFlow via webhook or API Function is TBD |

## Verified payload fields

| Date | Endpoint/event | Field | Meaning | Source | Doc updated |
| --- | --- | --- | --- | --- | --- |
| 2026-12-21 | Send template (both) | `agent_uuid` | Agent UUID string | user-provided API docs | `client-api.md` |
| 2026-12-21 | Send template (both) | `to` | Recipient phone number string | user-provided API docs | `client-api.md` |
| 2026-12-21 | Send template (both) | `template_name` | WhatsApp template name | user-provided API docs | `client-api.md` |
| 2026-12-21 | Send template (both) | `parameters` | Documented as string; values for template variables | user-provided API docs | `client-api.md` |
| 2026-12-21 | Send template (both) | `conversation_id` | Existing conversation UUID string | user-provided API docs | `client-api.md` |
| 2026-12-21 | Send template (both) | `template_components` | Documented as string; agent workaround passes Meta-formatted component array | user-provided API docs + `kipps-config/BUGS.md` | `client-api.md` |
| 2026-12-21 | Send template (WhatsApp agent) | `whatsapp_number` | Explicit sender WhatsApp number string | user-provided API docs | `client-api.md` |
| 2026-12-21 | Send template (response) | dynamic keys | `200` JSON object with dynamic string key/value pairs | user-provided API docs | `client-api.md` |

## Assumptions currently in docs

These are clearly marked as assumptions in the docs. Remove each row when the
fact becomes verified or the assumption is dropped.

| Assumption | Where | Status |
| --- | --- | --- |
| Tool auth can use `x-kipps-tool-key` or HMAC | `authentication.md` | ours (proposed to Kipps) |
| Event id can be `x-kipps-event-id` | `events-api.md` | ours (proposed) |
| One workspace per deployment | `README.md` | confirmed by user (single org) |
| Kipps can call our HTTP endpoint | `tools-api.md` | confirmed by user |
| Kipps will send events | `events-api.md` | TBD |
| `email`, `source`, and `tags` are present and correctly formatted for every contact in the prompt | `kipps-config/prompt-variables.md` | TBD — variable names and injection point verified; availability/format not guaranteed |

## Template for a new discovery

```md
| 2026-12-14 | Send text | `POST /...` | Request field `...` is required; response returns `...` | Kipps docs vX / sandbox call | `client-api.md`, `sending-messages.md` |
```

## Template for a new question

```md
| 17 | Send text | Does the API accept a client message id? | TBD |
```

## Next actions

- [ ] Ask Kipps for the full API reference (base URLs, auth, send, errors).
- [ ] Ask for sandbox credentials and a test workspace.
- [ ] Ask for event/webhook docs and a sample delivery.
- [ ] Ask for template management and approval flow.
- [ ] Capture one real sandbox send response (redacted) and mark it verified.
- [ ] Confirm whether `email`, `source`, and `tags` are always present and what
  exact formats (`tags` list vs CSV, `source` enum) they use; capture a redacted
  prompt log.
- [ ] Update `client-api.md` only after the above.
