# Development guide

## Prerequisites

- Node.js 20+
- Bun 1.2+ (the repo pins `bun@1.2.10`) for the dashboard
- Python 3.11+ for the FastAPI API (exact version TBD)
- A Kipps workspace and API token when working on integration behaviour

## Setup

### Dashboard (`apps/dashboard`)

```bash
cd apps/dashboard
bun install
bun run dev
```

Open <http://localhost:3000>. The demo UI works without Kipps credentials.

### API (`apps/api`) — not scaffolded yet

The FastAPI app does not exist yet. The planned shape is:

```
apps/api/
  routes/tools/    one file per Kipps tool
  routes/admin/    dashboard/admin endpoints
  jobs/            reminders, nudges, sweeper, polling
  plugins/         auth, logging, errors
```

When scaffolding lands, this section will list the interpreter, dependency file,
entrypoint, and test command. Do not assume them before then.

Copy `.env.example` to the API environment file (`.env.local` for Next.js,
the API's own env file later). Never commit real values.

## Commands

### Dashboard

| Command | Purpose |
| --- | --- |
| `bun run dev` | Start Next.js in development |
| `bun run build` | Production build |
| `bun run start` | Run the production build |
| `bun run lint` | ESLint |
| `bunx tsc --noEmit` | Type check |

Run these from `apps/dashboard`. There is no root `package.json`.

### API (once scaffolded)

Planned, names TBD:

| Command | Purpose |
| --- | --- |
| `uvicorn <entrypoint>:app --reload` | Run FastAPI in development |
| `<test runner>` | Run API tests |
| `<linter>` / `<type checker>` | Lint and type check |

## Environment variables

All Kipps variables are **server-only** and belong to the API, never the
dashboard. See `.env.example`.

| Variable | Required for | Notes |
| --- | --- | --- |
| `KIPPS_API_BASE_URL` | outbound | **TBD** — value from Kipps |
| `KIPPS_API_TOKEN` | outbound | We have a token; exact header/usage **TBD** |
| `KIPPS_WORKSPACE_ID` | outbound | Only if Kipps requires it (**TBD**) |
| `KIPPS_PHONE_NUMBER_ID` | outbound | Only if Kipps requires it (**TBD**) |
| `KIPPS_TOOL_KEY` | inbound | Shared key for tool calls; also HMAC secret |
| `KIPPS_WEBHOOK_SECRET` | inbound | HMAC secret for events |
| `KIPPS_API_TIMEOUT_MS` | outbound | Ours; default 10000 |
| `KIPPS_API_MAX_RETRIES` | outbound | Ours; default 2 |
| `KIPPS_ALLOW_INSECURE_DEV_AUTH` | local only | Ignored in production |
| `KFLOW_PUBLIC_URL` | links | Public base URL for links in messages |

Do not fill in Kipps' API shape from memory or from WhatsApp Cloud API docs.
Unknown outbound details stay `TBD` in `docs/kipps/discovery-log.md`.

## Conventions

### Dashboard (TypeScript)

- TypeScript strict. No `any` in new code; use `unknown` + validation.
- Prefer named exports. One concept per file.
- Keep components presentational. No business rules or Kipps calls.
- Use `@/` imports.
- Comments explain decisions and assumptions.

### API (Python)

- Routers in `apps/api/routes/` stay thin: parse → auth → delegate → respond.
- Pure rules go in `packages/core/`; no FastAPI imports there.
- Persistence goes through `packages/db/`; no ad-hoc SQL in routes.
- Kipps access goes through `packages/kipps-client/` only.
- Validate input at the boundary with the shared schema approach (TBD).
- No multi-tenant fields.
- Follow `snake_case` for files, functions, and variables.

### Shared

- JSON wire fields stay `camelCase` from the dashboard and tool contracts.
- Do not expose two different wire shapes for the same resource.

## How to add a business tool

1. **Write the contract first** in `docs/kipps/tools-api.md`: name,
   description, input schema, output, errors, examples. Add it to
   `docs/tool-contracts.md`.
2. **Add domain logic** if the tool changes state or enforces a policy. Put it
   in `packages/core/` and unit test it.
3. **Add the tool route** in `apps/api/routes/tools/<tool_name>.py`. It receives
   validated input and a context (db, clock, request id, Kipps client when
   needed) and returns a structured result.
4. **Register it** in the tools router/manifest.
5. **Add tests** under `apps/api/tests/` (layout TBD).
6. **Run** lint, typecheck, tests.
7. **Update the docs** if the contract changed.

A tool should be idempotent where possible, or accept an idempotency key for
side effects.

## How to add a Kipps API call

**Gate:** only after Kipps' real API is confirmed. Until then, keep the outbound
client unimplemented and the details `TBD`.

1. Record what you learned in `docs/kipps/discovery-log.md` with status
   `verified` and the source.
2. Update `docs/kipps/client-api.md` to match the verified contract.
3. Add the wire types/models to `packages/kipps-client/`.
4. Add a payload builder/mapper if it is not a one-liner.
5. Add a method to the Kipps client; reuse its timeout/retry/error handling.
6. Test with a fake transport; never call the real API in unit tests.
7. If anything is still unknown, stop and leave it `TBD`.

## Error handling

- Raise typed API errors from the error plugin in `apps/api/plugins/`.
- Routes return the standard error envelope with a request id.
- Upstream failures become `UPSTREAM_ERROR` / `UPSTREAM_TIMEOUT`, with the
  upstream status kept server-side.
- Validation failures return field-level details.
- Never return stack traces or secrets to callers.

## Logging

- Use the structured logger plugin.
- Redact `authorization`, `token`, `apiToken`, `apiKey`, `password`, `secret`,
  `toolKey`, `webhookSecret`.
- Log tool name, request id, duration, and outcome.
- Avoid logging full customer messages unless explicitly required for support.

## Testing strategy

The API test runner is **TBD** (Python). When it is chosen, cover:

```
tests/
  core/refund_policy_test.py
  core/routing_test.py
  plugins/auth_test.py
  routes/tools_registry_test.py
  routes/create_refund_request_test.py
  kipps_client_test.py          # fake transport
```

Priority:

1. Refund policy boundaries (window, progress, amount gate).
2. Routing score and skip rules.
3. Auth: valid key, invalid key, stale HMAC, bad signature.
4. Tool schema validation and error envelopes.
5. Kipps client retries/timeout with a fake transport.
6. Idempotency and duplicate refund prevention.

Dashboard UI tests are not set up yet.

## Code review checklist

- [ ] Does the change respect the dependency rules in
      `docs/architecture.md`?
- [ ] Is the dashboard free of business rules and Kipps calls?
- [ ] Are secrets API-only?
- [ ] Is every inbound request authenticated?
- [ ] Is input validated and output typed?
- [ ] Are assumptions documented, not implied?
- [ ] Did any file cross 400 lines?
- [ ] Is there a test for the business rule?
- [ ] Did the matching doc change too?
