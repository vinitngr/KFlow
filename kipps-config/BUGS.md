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
