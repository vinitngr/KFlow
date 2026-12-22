# Kipps.AI API & Billing Findings (`kflow`)

## 1. `/integrations/external/whatsapp/send-template/` Proxy & Parser Mismatch
* **Endpoint:** `POST /integrations/external/whatsapp/send-template/`
* **Issue:** Rejects `application/json`, fails with `'str' object has no attribute 'items'` on `multipart/form-data` string `parameters`, and throws `Unsupported media type "application/json"` on form-encoded/bracket `parameters[...]` inputs. Swagger also types `parameters` and `template_components` as `"string"`.
* **Workaround:** Use `POST /integrations/whatsapp-agent/send-template/` with `Content-Type: application/json`, explicit `whatsapp_number`, and Meta-formatted `template_components` array (`type: "body"`, `parameters: [{"type": "text", "text": "..."}]`) instead of `parameters` dict keys (which get uppercased into invalid component types like `BODY_1`).

## 2. Currency Toggle Still Bills in INR & Credits Only INR
* **Area:** Kipps credits / Razorpay checkout
* **Issue:** Switching display currency to USD (`$`) still opens Razorpay in INR (`₹`) and credits only INR credit amounts.
* **Workaround:** Account for INR billing/crediting directly in cost/credit tracking rather than relying on USD checkout conversion.

# Kipps API bugs / doc mismatches

Found during live contacts API testing on 2026-12-16 against `https://backend.kipps.ai`.

- `GET /tenant/credential-test/` returns 404; the documented credential test endpoint is not available on this host.
- Contact and tag IDs are UUID strings, while the reference shows integer IDs.
- `GET /api/v1/contacts/view-details/{phone}/` returns a trimmed contact missing `first_name`, `last_name`, and `phone_number`, with `tags` as names instead of tag objects.
- Contact tag shape is inconsistent: list/create/update return `tags` as objects, while view-details returns `tags` as string names.
- `PATCH /api/v1/contacts/contacts/{id}/` expects `tags` as tag names, not tag IDs as documented; passing an unknown string silently creates a new tag with that name.
- Contact `source` only accepts a fixed enum (e.g. `MANUAL`, `WHATSAPP`); the documented create example uses `"source": "kflow"`, which returns 400.
- `GET /api/v1/contacts/contacts/assignees/` returns a plain array, not the documented paginated `{count, next, previous, results}` shape.

## 3. WhatsApp template send docs/shape mismatch (agent endpoint)
* **Endpoint:** `POST /integrations/whatsapp-agent/send-template/` (canonical; confirmed by Kipps' public n8n node `KIPPS-AI/n8n-node-kipps-whatsapp-agent`)
* **Docs issue:** Swagger shows `parameters` and `template_components` as `"string"` with no real schema/example. That leads to wrong payloads.
* **Actual working shape (positional, no-header template):**
  ```json
  {
    "agent_uuid": "<uuid>",
    "to": "+91...",
    "whatsapp_number": "+91...",
    "template_name": "waitlist_joined",
    "parameters": { "body": ["val1", "val2", "val3"] }
  }
  ```
  Named params (per n8n node): `{"parameters":{"body":[{"name":"name","value":"John"}]}}`.
* **What fails:**
  * `template_components` as Meta-style array + no `parameters.body` => Kipps forwards to Meta but body params arrive as 0 (`(#132000) ... localizable_params (0) does not match expected (N)`).
  * `parameters` as dict keyed `body_1` etc => Kipps uppercases keys into invalid component types (`BODY_1`).
  * `parameters` as string/list, or `template_components` as string => Kipps Python errors (`'str'/'list' object has no attribute 'items'` / `'str' object has no attribute 'get'`).
* **Image-header templates (verified working):** use `parameters.header` as `[{"type":"image","link":"<https url>"}]` together with `parameters.body`. `template_components` is optional; the live Kipps web UI also sends it, but the send works without it. The old Meta-style header shape (`{"type":"image","image":{"link":"..."}}` in `template_components`) fails with 132012 "expected IMAGE, received UNKNOWN".
* **Verified:** 2026-12-22, live test: `course_launch` (IMAGE header + 5 body params) sent successfully (200, `delivery_status: "sent"`) using the `parameters.header/body` shape. Body-only `waitlist_joined` also confirmed.
