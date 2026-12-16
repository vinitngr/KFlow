# Kipps.AI API & Billing Findings (`kflow`)

## 1. `/integrations/external/whatsapp/send-template/` Proxy & Parser Mismatch
* **Endpoint:** `POST /integrations/external/whatsapp/send-template/`
* **Issue:** Rejects `application/json`, fails with `'str' object has no attribute 'items'` on `multipart/form-data` string `parameters`, and throws `Unsupported media type "application/json"` on form-encoded/bracket `parameters[...]` inputs. Swagger also types `parameters` and `template_components` as `"string"`.
* **Workaround:** Use `POST /integrations/whatsapp-agent/send-template/` with `Content-Type: application/json`, explicit `whatsapp_number`, and Meta-formatted `template_components` array (`type: "body"`, `parameters: [{"type": "text", "text": "..."}]`) instead of `parameters` dict keys (which get uppercased into invalid component types like `BODY_1`).

## 2. Currency Toggle Still Bills in INR & Credits Only INR
* **Area:** Kipps credits / Razorpay checkout
* **Issue:** Switching display currency to USD (`$`) still opens Razorpay in INR (`₹`) and credits only INR credit amounts.
* **Workaround:** Account for INR billing/crediting directly in cost/credit tracking rather than relying on USD checkout conversion.
