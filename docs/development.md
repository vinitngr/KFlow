# Development guide

## Prerequisites

- Node.js 20+
- Bun 1.2+ (the repo pins `bun@1.2.10`) for the dashboard
- Python 3.11+ for the FastAPI API (developed on 3.12)
- A Kipps workspace and API token when working on integration behaviour

## Setup

> Quick-start version (local + Docker, first-run claim, troubleshooting):
> [`setup.md`](./setup.md).

### Dashboard (`apps/dashboard`)

```bash
cd apps/dashboard
bun install
bun run dev
```

Open <http://localhost:3000>. The demo UI works without Kipps credentials.

### API (`apps/api`)

The FastAPI app uses a `src` layout. `kflow_api` is the importable package;
`src/` is only the source root.

```
apps/api/
  src/kflow_api/
    bootstrap.py       # create_app(), middleware, router registration
    main.py            # uvicorn entrypoint: app = create_app()
    config.py          # KFLOW_* settings
    routes/auth.py     # /api/auth
    routes/admin/      # protected /api/admin routes
    services/auth.py   # sessions, password hashing, password tokens
    plugins/           # auth dependency/middleware, errors, request id
    schemas/           # Pydantic request/response models
  tests/
  data/                # local SQLite database (gitignored)
```

```bash
cd apps/api
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn kflow_api.main:app --reload --timeout-graceful-shutdown 3
```

> The `--timeout-graceful-shutdown` is required for `--reload`: the dashboard's
> notification SSE stream stays open, and uvicorn otherwise waits on that
> connection forever during a reload. Browsers reconnect automatically.

The API runs at <http://localhost:8000>. Copy the repo-root `.env.example` to
`.env` (`cp .env.example .env`); FastAPI loads that file regardless of CWD. The
dashboard reads `KFLOW_API_URL` / `KFLOW_SESSION_COOKIE_NAME` from
`apps/dashboard/.env.local` if present (optional locally; defaults match the
dev servers). Never commit real values.

The dashboard proxies `/api/*` to `KFLOW_API_URL` (default
`http://localhost:8000`) and validates the session cookie in `proxy.ts` before
rendering app pages.

## Commands

Or use the justfile from the repo root: `just` lists everything, and `just ci`
runs what CI runs. Run `just api` / `just web` for the dev servers, and
`just docker-up` / `just docker-down` / `just docker-reset` for the Docker
Compose stack in [`../infra/`](../infra/README.md).

### Dashboard

| Command | Purpose |
| --- | --- |
| `bun run dev` | Start Next.js in development |
| `bun run build` | Production build |
| `bun run start` | Run the production build |
| `bun run lint` | ESLint |
| `bunx tsc --noEmit` | Type check |

Run these from `apps/dashboard`. There is no root `package.json`.

### API

Run these from `apps/api` with the virtualenv active (or use `.venv/bin/...`).

| Command | Purpose |
| --- | --- |
| `.venv/bin/uvicorn kflow_api.main:app --reload --timeout-graceful-shutdown 3` | Run FastAPI in development |
| `.venv/bin/pytest` | Run API tests |
| `.venv/bin/python -m compileall src` | Basic syntax check (no linter configured yet) |

## Environment variables

All Kipps variables are **server-only** and belong to the API, never the
dashboard. See `.env.example`.

| Variable | Required for | Notes |
| --- | --- | --- |
| `KFLOW_ENV` | API | `development` (default) or `production`; production forces secure cookies + JSON logs |
| `KFLOW_DATABASE_URL` | API | SQLAlchemy URL; default `sqlite:///./data/kflow.db` anchored at the repo root |
| `KFLOW_AUTO_CREATE_TABLES` | API | Create missing tables at boot; default `true` |
| `KFLOW_PUBLIC_URL` | links | Public dashboard base URL used in claim/invite/reset links |
| `KFLOW_API_PUBLIC_URL` | webhooks | Public API base URL; Razorpay webhook URL in Settings derives from it |
| `KFLOW_LOG_LEVEL` / `KFLOW_LOG_FORMAT` | API | Log level + `dev` / `json` / empty auto |
| `KFLOW_CORS_ORIGINS` | API | Comma-separated extra origins; same-origin proxying needs none |
| `KFLOW_BOOTSTRAP_TOKEN` | API | Optional fixed first-run claim token; unset = random per fresh DB |
| `KFLOW_SESSION_COOKIE_NAME` | API + dashboard | Cookie name; default `kflow_session` |
| `KFLOW_SESSION_TTL_HOURS` | API | Session lifetime; default 168 (7 days) |
| `KFLOW_COOKIE_SECURE` | API | Force Secure cookies; defaults to on in production |
| `KFLOW_PASSWORD_TOKEN_TTL_MINUTES` | API | Setup/reset link lifetime; default 60 |
| `KFLOW_EXPOSE_PASSWORD_LINKS` | API | Dev only; returns setup/reset URLs in responses. Forced off in production |
| `KFLOW_WORKSPACE_NAME` / `KFLOW_SUPPORT_EMAIL` | API | Seed the settings row on first boot; the DB takes over afterwards |
| `KFLOW_EMAIL_FROM_NAME` / `KFLOW_EMAIL_FROM_ADDRESS` | API | Seed values for the email sender identity |
| `KFLOW_BREVO_API_KEY` | API | Fallback Brevo key; Settings → Email key takes precedence. Unset = console sender |
| `KFLOW_EMAIL_LINK_SECRET` | API | HMAC secret for signed escalation email action links. Required in production; dev uses a stable fallback |
| `KFLOW_EMAIL_LINK_TTL_HOURS` | API | Expiry for escalation email action links; default 72 |
| `KFLOW_KIPPS_INBOX_URL` | API | Kipps WhatsApp chat URL template shown read-only in Settings |
| `KFLOW_API_URL` | dashboard | Next.js rewrite/proxy target; default `http://localhost:8000` |
| `KIPPS_API_TOKEN` | outbound | Kipps contacts/tags mirror token; empty disables mirroring (local writes still succeed) |
| `KIPPS_API_BASE_URL` | outbound | Verified Kipps API base; default `https://backend.kipps.ai` |
| `KIPPS_API_TIMEOUT_MS` / `KIPPS_API_MAX_RETRIES` | outbound | Client timeout/retry settings; defaults 10000 / 2 |
| `KIPPS_CONTACT_SYNC_ENABLED` | outbound | Toggle best-effort contact/tag mirroring; default `true` |
| `KIPPS_TOOL_KEY` | inbound | Seeds the first hashed API key on boot when no key exists yet; then DB keys win |

Razorpay test keys are **not** env vars — set them in Dashboard → Settings →
Payments (write-only, stored in workspace settings).

Unused design-era variables (`KIPPS_WORKSPACE_ID`, `KIPPS_PHONE_NUMBER_ID`,
`KIPPS_WEBHOOK_SECRET`, `KIPPS_ALLOW_INSECURE_DEV_AUTH`) were removed from
`.env.example`; none are read by the current code.

Do not fill in Kipps' API shape from memory or from WhatsApp Cloud API docs.
Unknown outbound details stay `TBD` in `docs/kipps/discovery-log.md`.

## Authentication

KFlow auth is owned by FastAPI. Next.js renders forms and proxies `/api/*`; it
does not mint or read sessions itself.

- Email + password only for now. OAuth is deferred.
- Sessions are opaque random tokens in an `HttpOnly`, `SameSite=Lax` cookie.
  Only a SHA-256 hash of the token is stored in `auth_sessions`.
- Every `/api/admin/*` request is checked by `AdminAuthMiddleware` and again by
  the `get_current_user` dependency. Adding a route without the dependency still
  fails closed.
- `apps/dashboard/proxy.ts` validates the cookie against `/api/auth/me` before
  rendering any `(app)` page and redirects to `/login?next=...` otherwise.
- Invites are admin-only (`POST /api/admin/team`). The invitee receives a
  single-use setup link (`/setup-password?token=...`) by email.
- Forgot password creates a single-use reset link (`/reset-password?token=...`)
  and revokes all existing sessions when the password changes.

**First run (Rancher-style claim).** No admin credentials exist in the
environment. On a fresh database the API prints a boxed notice to its log:

```text
│  KFlow is not set up yet — claim the workspace to become the Owner.      │
│  Open this link, pick your email + password, and you're in:              │
│  http://localhost:3000/setup-owner?token=...                             │
```

- The token is persisted in the DB, so restarting against the **same**
  database reprints the **same** URL — no new token is generated.
- Opening the link shows a claim form (name, email, password). Submitting
  creates the Owner account, consumes the token and signs the user in.
- Once an Owner exists the pending token is deleted at boot and the box
  never appears again. Point the server at a different (or deleted) database
  to start over.
- `KFLOW_BOOTSTRAP_TOKEN` can pin a fixed token for automated setups.

**Roles.** Owner (the claimed account, untouchable) > Admin > Manager >
Member. Invites and member management live in Admin → Team (`/api/admin/team`).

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

Logging is implemented in `kflow_api/plugins/logging.py`:

- **Dev format by default** — one readable line per event with colors in a
  terminal:
  `18:45:59 INFO  kflow: request completed method=GET path=/health status=200 duration_ms=15.5`
- **JSON format in production** — one JSON object per line: `ts` (UTC
  ISO-8601), `level`, `logger`, `message`, plus structured `extra` fields.
  Force either with `KFLOW_LOG_FORMAT=dev|json`.
- `configure_logging(settings.log_level, settings.resolved_log_format)` runs
  from `create_app()` and is idempotent. `KFLOW_LOG_LEVEL` controls it (default
  `INFO`).
- `RequestLoggingMiddleware` logs every request with status and duration.
  Liveness paths (`/health`) log at DEBUG so INFO stays readable. Uvicorn's
  plain access log is demoted so requests are logged once, by us.
- `redact()` masks values under sensitive keys (`password`, `token`, `secret`,
  `authorization`, `api_key`, `cookie`, ...) before anything reaches the logs,
  including inside nested dicts and lists.
- Log request **path** only, never the query string — reset/setup links carry
  tokens in query params.
- Unhandled exceptions are logged with a traceback by the request middleware
  and returned to the client as `INTERNAL_ERROR` without internals.

Never call `print()`. Log through `logging.getLogger("kflow")` (or a child of
it) with structured `extra` fields.

## Workspace settings, API keys and email

Admin-level workspace state lives in two places, on purpose:

- **DB (`workspace_settings` row, editable in Settings)** — workspace name,
  support email, the tag vocabulary (`tags`), email provider + sender
  identity, escalation rules, refund policy. `PATCH /api/admin/settings`
  accepts a partial document and only writes the sections the client sent;
  the dashboard shows a Save bar per tab instead of auto-save. Tags are the
  AI's vocabulary for labeling chats/sessions; escalation rules may only
  reference tags from that list, and removing a tag cascades its rule.
- **Server env (read-only in Settings)** — the Kipps inbox URL, webhook URL
  and email credentials. These are configuration we *consume*, not state we
  own; they never appear editable in the dashboard.

### API keys we issue

`api_keys` stores **hash-only** tokens (SHA-256, like sessions). Creation
returns the raw `kflow_live_…` token exactly once; Settings shows only a
prefix plus `createdAt`/`lastUsedAt`. Revoke is idempotent. When
`KIPPS_TOOL_KEY` is set in the environment and no key exists yet, boot seeds
it as "Kipps (from environment)" so existing deployments keep working — the
DB is the source of truth once a row exists. See
[`docs/kipps/authentication.md`](kipps/authentication.md).

### Email delivery (`packages/email`, Python package `kflow_email`)

`EmailSender` protocol + a provider registry (`BUILDERS` in `factory.py`).
Adding a provider = one adapter module + one registry entry. `ConsoleSender`
is the default (logs the email, delivers nothing); `BrevoSender` posts to
Brevo's documented API (`/v3/smtp/email`) when its key is saved under Settings → Email.
The key is write-only in the settings API and stored in workspace settings, like
payment gateway credentials. Existing `KFLOW_BREVO_API_KEY` setups remain valid
as a fallback; a saved key takes precedence.
`POST /api/admin/settings/test-email` exercises the current provider and
reports whether anything was actually delivered.

### Account (self-service)

`/api/auth/me` returns profile timestamps (`createdAt`, `updatedAt`,
`lastLoginAt`, `isActive`) and workspace branding (name + logo URL).
`PATCH /api/auth/me` updates the display name; `POST /api/auth/change-password`
revokes other sessions; `/api/auth/sessions` lists active sessions and allows
per-session revoke. Settings → Account is reachable by every signed-in user;
the other settings tabs are admin-writable, read-only for members.

### Branding

`PUT/DELETE /api/admin/branding/logo` takes the raw image bytes with an
explicit `content-type` (SVG/PNG/JPEG/WebP, ≤ 256 KB). `GET /api/branding/logo`
is public (login page + favicon candidate) and serves uploaded SVGs with a
strict CSP so inline scripts can never run.

## Testing strategy

The API and Python packages use **pytest**. Tests never touch the network:
Razorpay and Kipps clients inject fake transports.

```bash
just api-test        # API suite (in-memory SQLite fixtures)
just email-test      # packages/email

# Extra package suites (run with the API virtualenv)
cd apps/api
.venv/bin/python -m pytest ../../packages/core/tests -q
.venv/bin/python -m pytest ../../packages/kipps-client/tests -q
.venv/bin/python -m pytest ../../packages/payments/tests -q
```

Coverage highlights (38 API test modules):

- **Auth/team/settings:** login, sessions, Owner claim bootstrap, invite →
  setup, forgot → reset, roles, settings, branding.
- **Courses/contacts/tags:** catalog CRUD, batches/calendar, learners/demo,
  contact identity/dedupe, tag rules + Kipps mirror sync.
- **Payments/refunds/demand:** order state machine, Razorpay adapter + webhook
  signature/replay, refund policy + tools, demand dedupe + tags.
- **Tools/HTTP contracts:** API-key auth, tool schemas/envelopes, learner
  context, escalations, SSE notifications, logging redaction, error envelopes.

Dashboard: TypeScript check + production build run in CI; UI tests are not set
up yet.

## CI

`.github/workflows/ci.yml` runs on every push to `main` and on pull requests:

| Job | Steps |
| --- | --- |
| `api` | Python 3.12, `pip install -r apps/api/requirements.txt`, API `pytest`, email tests, core tests |
| `dashboard` | Bun 1.2.10, `bun install --frozen-lockfile`, `tsc --noEmit`, `next build` |

Update this file when new surfaces land (lint for the dashboard once the demo
hook is refactored; API linting/type checks when a linter is chosen).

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
