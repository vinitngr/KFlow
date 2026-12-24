# Kipps.AI API & Billing Findings (`kflow`)

Live testing against `https://backend.kipps.ai` on 2026-12-16 → 2026-12-22.
All findings below are **functional / docs / billing bugs**. No confirmed
security vulnerability (auth bypass, IDOR, data exposure) was found.

---

## 1. WhatsApp template send — external endpoint proxy/parser bug
* **Endpoint:** `POST /integrations/external/whatsapp/send-template/`
* **Issue:**
  * Rejects `application/json` (`Unsupported media type "application/json"`).
  * With `multipart/form-data` and a string `parameters` field: server throws
    Python `'str' object has no attribute 'items'`.
  * With form-encoded / bracket `parameters[...]` fields: `Unsupported media
    type "application/json"`.
  * Swagger types `parameters` and `template_components` as `"string"` with no
    schema/example, which leads callers to send invalid shapes.
* **Working alternative:** use `POST /integrations/whatsapp-agent/send-template/`
  with `Content-Type: application/json`, explicit `whatsapp_number`, and the
  positional `parameters` shape (`{"body": [...]}`) — see #3.

## 2. WhatsApp template send — agent endpoint payload/docs mismatch
* **Endpoint:** `POST /integrations/whatsapp-agent/send-template/`
* **Docs issue:** Swagger shows `parameters` and `template_components` as
  `"string"` with no real schema/example.
* **What fails live:**
  * Meta-style `template_components` array without `parameters.body` → Kipps
    forwards to Meta with 0 body params:
    `(#132000) ... localizable_params (0) does not match expected (N)`.
  * `parameters` dict keyed `body_1` etc. → Kipps uppercases keys into invalid
    component types (`BODY_1`).
  * `parameters` as string/list, or `template_components` as string → Python
    errors (`'str'/'list' object has no attribute 'items'`,
    `'str' object has no attribute 'get'`).
  * Image-header templates with old Meta shape
    `{"type":"image","image":{"link":"..."}}` in `template_components` → Meta
    `132012 header: Format mismatch, expected IMAGE, received UNKNOWN`.
* **Working shapes (verified live 2026-12-22):**
  * Body-only (positional):
    ```json
    {
      "agent_uuid": "<uuid>",
      "to": "+91...",
      "whatsapp_number": "+91...",
      "template_name": "waitlist_joined",
      "parameters": { "body": ["val1", "val2", "val3"] }
    }
    ```
  * Named params (per Kipps public n8n node):
    `{"parameters":{"body":[{"name":"name","value":"John"}]}}`
  * Image header + body (`course_launch`):
    ```json
    {
      "agent_uuid": "<uuid>",
      "to": "+91...",
      "whatsapp_number": "+91...",
      "template_name": "course_launch",
      "parameters": {
        "header": [{ "type": "image", "link": "https://.../banner.jpg" }],
        "body": ["v1", "v2", "v3", "v4", "v5"]
      }
    }
    ```
    `template_components` is optional; the live Kipps web UI also sends it, but
    the send works without it.

## 3. UI/billing — currency toggle shows USD but checkout/credits stay INR
* **Area:** Kipps dashboard credits / Razorpay checkout
* **Issue:** The currency toggle only changes the display symbol. Switching it
  to USD (`$`) still opens Razorpay checkout in INR (`₹`) and credits only the
  INR amount.
* **Repro:**
  1. In the Kipps dashboard credits/billing area, switch the display currency
     from INR to USD.
  2. Start a credit purchase; Razorpay opens in INR (`₹`).
  3. Complete/check the credit balance: credited amount is in INR.
* **Expected:** checkout and credited units match the selected currency, or the
  toggle should be disabled/clearly labelled as display-only (INR billing).
* **Workaround:** account for INR billing/crediting directly rather than
  relying on USD checkout conversion.

---

# Contacts API bugs / doc mismatches

Found during live contacts API testing on 2026-12-16 against
`https://backend.kipps.ai` (auth header `Authorization: Api-Key <key>`).

## 4. Documented credential-test endpoint returns 404
* **Endpoint:** `GET /tenant/credential-test/`
* **Repro:** call it with a valid API key.
* **Expected:** `{ "message": "Credentials are valid." }` (per reference).
* **Actual:** HTTP 404. Auth has to be checked via `GET /api/v1/contacts/tags/`.

## 5. Contact/tag IDs are UUID strings, not integers
* **Endpoints:** `GET /api/v1/contacts/contacts/`, `GET /api/v1/contacts/tags/`
* **Repro:** list contacts/tags and inspect `id`.
* **Expected per reference:** integer IDs.
* **Actual:** UUID strings (e.g. `52b38f3d-29e1-4b15-a1f3-91e88b63f761`).

## 6. `view-details` returns sparse contact and inconsistent tag shape
* **Endpoint:** `GET /api/v1/contacts/view-details/{phone}/`
* **Repro:** call it for a known phone; compare with the same contact from the
  list endpoint.
* **Actual:**
  * Missing `first_name`, `last_name`, and `phone_number`.
  * `tags` is a list of tag **name strings**, while list/create/update return
    `tags` as **objects** (`{id, name, created_at, updated_at}`).

## 7. Unknown phone returns HTTP 200 with null contact
* **Endpoint:** `GET /api/v1/contacts/view-details/{phone}/`
* **Repro:** call it with any phone that is not a contact.
* **Expected:** 404 (per reference).
* **Actual:** HTTP 200 with:
  ```json
  {"id": null, "email": null, "tags": [], "custom_fields": {}, "source": null}
  ```

## 8. `PATCH` contact tags expects names, not IDs; unknown names silently create tags
* **Endpoint:** `PATCH /api/v1/contacts/contacts/{id}/`
* **Repro 1:** send `{"tags": ["<existing-tag-uuid>"]}`. The documented tag-ID
  array does not apply the tag as expected.
* **Repro 2:** send `{"tags": ["some-unknown-name"]}`. The API silently creates a
  new tag named `some-unknown-name` and attaches it instead of rejecting or
  matching by ID.
* **Actual working shape:** full replacement array of tag **names** (not IDs);
  omitting a name removes that tag.

## 9. `source` enum rejects the documented create example
* **Endpoint:** `POST /api/v1/contacts/contacts/`
* **Repro:** create a contact with the documented example `"source": "kflow"`.
* **Expected per reference:** accepted.
* **Actual:** HTTP 400. Only this fixed enum is accepted: `MANUAL`, `WHATSAPP`,
  `CSV`, `META_ADS`, `GOOGLE_ADS`, `ZOHO_CRM`, `LINKEDIN_ADS`, `GOOGLE_SHEET`,
  `WEB_CALL`, `PHONE_CALL`, `WORKFLOW_WEBHOOK`, `VOICE_CALL`, `MCP`.

## 10. `assignees` returns a bare array, not paginated
* **Endpoint:** `GET /api/v1/contacts/contacts/assignees/`
* **Repro:** call the endpoint and inspect the top-level type.
* **Expected per reference:** `{count, next, previous, results}`.
* **Actual:** plain array `[{id, name}, ...]`.

---

# Agent integration observations

- Kipps API Function **headers do not interpolate** `{{phone_number}}`; the
  header arrives literally as `{{phone_number}}`. Prompt variables work only in
  agent instructions (`<debug_variables>`), not in Function headers or
  auto-filled tool arguments.
- Agent replies using `||` between lines / appended to URLs are LLM output
  formatting, not a KFlow tool-output issue. We mitigated with prompt rules and
  structured JSON tool responses.
