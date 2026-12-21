<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

# KFlow — agent guide

## What this project is

KFlow is a **single-org edtech operations layer** that sits on top of **Kipps.ai**.

- **Kipps.ai** owns the WhatsApp channel and the conversational AI. It receives
  learner messages, answers them, and calls KFlow when it needs business
  actions.
- **KFlow** owns the internal ops: courses, orders, refunds, unmet-course
  demand, team routing, escalation, broadcasts, and the admin panel.
- KFlow is **not multi-tenant**. One deployment serves one organisation. Team
  members sign in and see/modify the same workspace. There is no tenant id in
  requests or data models.
- The repo is a **monorepo with two runtimes**:
  - `apps/dashboard/` — Next.js. **UI only**, no business logic, no Kipps calls.
  - `apps/api/` — **FastAPI (Python)**. Owns the tool API, admin API, jobs, and
    the Kipps integration.
- The dashboard is mostly wired to the FastAPI API (auth, courses, enrollments,
  refunds, requests, tags/contacts, team, activity, settings); some panels
  (demand view, parts of overview, broadcast composer) still use demo data or
  await Kipps' verified send API. See `docs/TODO.md` for what remains.

The one-line mental model:

> Kipps is the WhatsApp brain. KFlow is the business brain behind it.

## Hard rule: never invent Kipps' API

We do **not know** most of Kipps' outbound API yet (only contacts/tags/
assignees/custom-fields and prompt variables are verified; send, templates,
conversations, voice, events remain unconfirmed).

- **Our contracts** (what Kipps calls on us) may define JSON: request envelope,
  tool input/output, error envelope, event endpoint, auth headers. That is our
  side and we own it.
- **Kipps' contracts** (what we call on them) must stay **TBD** until confirmed:
  no invented endpoint paths, no invented request bodies, no invented response
  fields, no invented error codes.
- When Kipps details arrive, record them in `docs/kipps/discovery-log.md` as
  `verified`, then update `docs/kipps/client-api.md`. Until then, mark every
  outbound detail `TBD`.
- Do not copy WhatsApp Cloud API shapes and present them as Kipps' API.
- Do not let a code comment, type, or test imply an unverified Kipps shape is
  real.

## Current state (read before coding)

| Area | Status |
| --- | --- |
| Next.js dashboard (`apps/dashboard`) | Working; live on auth/team/settings/courses/enrollments/refunds/requests/tags-contacts/activity; demand view + some overview panels still demo; broadcast composer pending Kipps send |
| Admin/team pages | Working against the real API |
| FastAPI API (`apps/api`) | Auth, sessions, invites/reset, roles, courses, contacts, tags, enrollments, payments (Razorpay test), refunds, demand, requests/escalations, activity, settings, branding, structured logging |
| Kipps tool API | Implemented under `/api/tools/*`: ping, courses, payments, waitlist, refunds, team help, demo, learner context, escalations (hashed API keys) |
| Kipps REST client | Contacts/tags SDK implemented (`packages/kipps-client`); send/messaging/voice/events **TBD** |
| Persistence (`packages/db`) | SQLAlchemy models + SQLite for all current domains (dev boot migrations) |
| Visuals / infra | Root README, Mermaid + Excalidraw folder (`docs/diagrams/`), Docker Compose (`infra/`) |
| Tests | API pytest suite + packages/core, email, payments, kipps-client suites; dashboard has no UI tests (CI runs tsc + build) |
| CI | `.github/workflows/ci.yml`: API/email/core tests + dashboard typecheck/build |
| Multi-tenancy | Explicitly out of scope |

**Do not invent Kipps endpoints or response shapes as if they are confirmed.**
Anything not verified goes in `docs/kipps/discovery-log.md` with status `TBD`
or `assumed`. When the user supplies real Kipps API details, update the docs
first, then the client.

## Documentation map

Read these before changing the matching area:

- `docs/README.md` — documentation index.
- `docs/setup.md` — local + Docker setup, first-run owner claim, troubleshooting.
- `docs/architecture.md` — layers, dependency rules, current structure.
- `docs/diagrams/` — Mermaid diagrams + Excalidraw drop-in folder.
- `infra/README.md` — Docker Compose stack (API + dashboard + SQLite volume).
- `docs/tools-catalog.md` — living tool catalog (inputs, policy, status).
- `docs/tool-contracts.md` — index of tool contracts.
- `docs/kipps-setup.md` — how to configure the Kipps side.
- `docs/development.md` — setup, commands, conventions, how to add a tool.
- `docs/domain/edtech.md` — learners, orders, courses, refunds, demand, routing.
- `docs/refactor-plan.md` — safe order to decouple and split large files.
- `docs/kipps/README.md` — integration overview and responsibility split.
- `docs/kipps/authentication.md` — inbound auth (ours); outbound token usage TBD.
- `docs/kipps/tools-api.md` — **our** API that Kipps calls.
- `docs/kipps/sending-messages.md` — our send flow + internal contract; Kipps
  wire shape TBD.
- `docs/kipps/client-api.md` — outbound Kipps integration; **TBD until Kipps
  provides the real API**.
- `docs/kipps/events-api.md` — our inbound event receiver; Kipps wire shape TBD.
- `docs/kipps/discovery-log.md` — verified vs assumed Kipps behaviour.

## Architecture rules

Follow these unless the user explicitly overrides them.

1. **Two runtimes, one direction.**
   - `apps/dashboard` → its own `components/`, `hooks/`, `lib/` only. It never
     imports Python or calls Kipps.
   - `apps/api` → `packages/*`. Pure rules live in `packages/core`.
   - `packages/kipps-client` is the only place that talks to Kipps.
2. **The dashboard is UI only.** No business rules, no refund policy, no routing
   algorithm, no Kipps HTTP in `apps/dashboard`. It renders data and calls the
   KFlow API. The current mock provider is temporary.
3. **Kipps code lives in one place.** All Kipps HTTP, auth, mapping, and error
   handling belongs in `packages/kipps-client/`. No route, job, or component may
   call Kipps directly.
4. **Tools are thin and registered.** Each business tool gets one file under
   `apps/api/routes/tools/`. It validates input, calls `packages/core`, returns a
   structured result. No HTTP/UI concerns beyond the route boundary.
5. **Route handlers stay thin.** FastAPI routers in `apps/api/routes/` parse the
   request, verify auth (`apps/api/plugins/`), delegate, and return a response.
   No business rules in route files.
6. **Domain logic is framework-free.** Refund policy, routing score, demand
   dedupe, and status transitions live in `packages/core/` as pure functions or
   classes so they can be tested without FastAPI or Next.js.
7. **Single org, default organization anchor.** The API and dashboard stay
   single-org: there is no org create/switch API or UI yet. Every table except
   `organizations` carries `org_id` (FK to `organizations`) defaulting to the
   seeded row (id=1); new rows are always created under the default org. Do not add
   `tenantId`/`workspaceId` to domain wire contracts or tool inputs. Future
   multi-tenant adds the org API, URL scoping, and request-level org resolution.
8. **Secrets stay server-side.** The dashboard must never receive Kipps tokens.
   Config is read by `apps/api` only. Never prefix Kipps tokens with
   `NEXT_PUBLIC_`.
9. **Verify every inbound call.** Tool and event endpoints must verify the
   Kipps key or HMAC signature before parsing business input.
10. **Idempotency matters.** Sending messages and creating refunds should
    accept/emit an idempotency key so retries do not duplicate side effects.
11. **No silent failures.** Throw typed errors, log with redaction, and return
    the standard API error envelope.
12. **Data access goes through named functions.** Routes, jobs, and components
    must not issue SQLAlchemy queries or call `Session` methods directly. Put
    reads/writes in a named function in the service/repository layer so caching
    or a different access path can be added later without touching callers.
    `get_db` hands the session to those functions only; do not scatter
    `db.get` / `db.scalar` / `select(...)` calls across routes, serializers, or
    other modules.

## File and module conventions

- Prefer one named export per file, matching the file name.
- Keep modules focused. Target **under 300 lines**; treat **400 lines** as a
  hard ceiling. Split by responsibility, not by arbitrary line count.
- Large existing files that still violate this (dashboard):
  - `apps/dashboard/hooks/use-kflow.tsx` (~1,170 lines) — split by domain in
    the refactor plan.
  - `apps/dashboard/lib/mock-data.ts` (~660 lines) — split into seed modules.
  - `apps/dashboard/components/views/settings-view.tsx` (~310 lines) — split
    settings tabs.
- No barrel files that re-export half the app. Small `index.ts`/`__init__.py`
  files at a feature boundary are fine.
- **Dashboard (TypeScript):** use `@/` absolute imports; files
  `kebab-case.ts`, components/functions `camelCase`, classes `PascalCase`,
  constants `SCREAMING_SNAKE_CASE`.
- **API (Python):** files `snake_case.py`, functions/variables `snake_case`,
  classes `PascalCase`, constants `SCREAMING_SNAKE_CASE`. Follow FastAPI's
  router/dependency pattern.
- **Shared contracts:** JSON field names stay `camelCase` (the dashboard and the
  tool API already use them). Map to Python `snake_case` at the boundary if the
  API chooses Pythonic models; do not leak two wire shapes.
- Types: dashboard UI types live in `apps/dashboard/lib/types.ts`; shared wire
  contracts live in `packages/shared/`; Kipps-owned wire models live only in
  `packages/kipps-client/schemas/`.
- **Schema homes** — one owner per shape, never copy a shape across homes:

  | Shape | Home |
  | --- | --- |
  | Kipps-owned payloads (what we send Kipps, what Kipps returns, webhook/event bodies) | `packages/kipps-client/schemas/` |
  | Our inbound contracts (tool input/output, event receiver) that Kipps calls | `apps/api/src/kflow_api/schemas/` |
  | Dashboard ⇄ API wire types | `packages/shared/` (stack still TBD) |
  | Artifacts pasted into Kipps (system prompt, function JSON, templates) | `kipps-config/` |

  Rules: no Kipps field name appears outside `packages/kipps-client/`; no Kipps
  payload dict is hand-written in a route, service, job, or test; a Kipps wire
  model is added only after `docs/kipps/discovery-log.md` marks it `verified`.
  The full rule set is in `packages/kipps-client/README.md`.
- **Build payloads from models, not literals.** A request or response body is a
  Pydantic model from its schema home, imported and constructed with keyword
  arguments — not a dict literal returned from a route or service. Map DB rows
  in one serializer function and return the model type; annotate the handler
  with it so FastAPI validates it. This keeps the wire shape in one file, makes
  renames a type error instead of a silent typo, and lets the OpenAPI schema and
  the tests agree. See `docs/examples/payload-models.md`. A few infrastructure
  dicts still predate the rule (`plugins/errors.py`, `plugins/logging.py`, both
  health handlers, `bootstrap.py` tools docs); they are deferred cleanup in
  `docs/TODO.md` Part 5, not a precedent.
- Comments explain **why**, not what. Document assumptions and trade-offs.

## Planned folder structure

```
kflow/
├─ apps/
│  ├─ dashboard/             # Next.js. UI only, no business logic.
│  │  ├─ app/                # App Router pages
│  │  ├─ components/         # shell, views, modals, ui
│  │  ├─ hooks/              # demo provider (temporary)
│  │  ├─ lib/                # UI types, helpers, mock data
│  │  └─ package.json
│  └─ api/                   # FastAPI (Python)
│     ├─ routes/tools/       # one file per Kipps tool
│     ├─ routes/admin/       # dashboard/admin API
│     ├─ jobs/               # reminders, nudges, sweeper, polling
│     └─ plugins/            # auth (shared key/HMAC), logging, errors
├─ packages/
│  ├─ kipps-client/          # only Kipps boundary: transport + schemas/
│  ├─ core/                  # PURE rules: policy, state machines,
│  │                         # matching, 24h window, caps, routing
│  ├─ db/                    # persistence schema, migrations, seed
│  └─ shared/                # wire schemas/types shared by dashboard + api
├─ docs/                     # architecture, diagrams, contracts, setup
├─ kipps-config/             # system prompt, function JSON, templates, KB docs
├─ scripts/                  # first-hour API test, demo reset, demo clock
├─ .env.example
└─ README.md
```

Placeholders for folders that are not built yet are tracked with `.gitkeep`.

### Stack decisions still open

- `packages/db` was proposed with Prisma, which is a Node tool. The API is
  **Python/FastAPI**, so the DB layer needs a Python-compatible choice (e.g.
  SQLAlchemy/Alembic) or a deliberate exception. **Do not assume a tool yet.**
- `packages/shared` was proposed with Zod. Zod is TypeScript-only. Sharing
  schemas with FastAPI needs a decision (OpenAPI/JSON Schema generation or
  duplicated typed models). **TBD.**
- `packages/kipps-client` is described as a "typed wrapper". Its language
  follows the API server (Python) unless the team decides otherwise. **TBD.**

## Commands

```bash
# Dashboard (Next.js)
cd apps/dashboard
bun install
bun run dev        # next dev
bun run build      # next build
bun run lint       # eslint

# API (FastAPI)
cd apps/api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn kflow_api.main:app --reload --timeout-graceful-shutdown 3
pytest
```

Node 20+ is required by Next 16. Bun is the package manager (`bun@1.2.10`).
The API runs on Python 3.11+ (developed on 3.12). There is no root
`package.json`; dashboard scripts run from `apps/dashboard`.

## How to add a business tool (once implementation starts)

1. Define the input schema and output in `docs/kipps/tools-api.md`; add it to
   the index in `docs/tool-contracts.md`.
2. Add the pure rule/transition to `packages/core/` if one is needed.
3. Add one file in `apps/api/routes/tools/<tool_name>.py` (snake_case). It
   validates input, calls `packages/core`, and returns the structured result.
4. Register it in the tools router/manifest.
5. Add a test in `apps/api/tests/` (or the chosen Python test layout).
6. Run lint, typecheck, and tests for the API.
7. Update the manifest/examples if the contract changed.

The Next.js dashboard must not implement its own copy of the rule. It calls the
API.

## How to add a Kipps API call

Only start after Kipps' real API is confirmed.

1. Record the endpoint, request, response, and errors in
   `docs/kipps/discovery-log.md` with status `verified` and the source.
2. Update `docs/kipps/client-api.md` to match the verified contract.
3. Add the wire model to `packages/kipps-client/schemas/` — one flat module per
   payload family (e.g. `messages.py`, `events.py`, `common.py`).
4. Add a mapper if the payload is non-trivial.
5. Add a method to the Kipps client. Do not call Kipps elsewhere.
6. Test with a fake transport based on the verified shape.
7. If something is still unknown, keep it `TBD` and stop — do not guess.

## Security checklist for every new endpoint

- [ ] Auth is verified before reading business input.
- [ ] HMAC comparison is timing-safe.
- [ ] Replay window is enforced for signed requests.
- [ ] Secrets are read from server env only.
- [ ] Errors do not leak tokens or upstream payloads.
- [ ] Logs redact authorization/token/password fields.
- [ ] Input is validated against an explicit schema.
- [ ] Side-effecting calls accept an idempotency key.

## Do not

- Do not add multi-tenant fields or tenant resolution.
- Do not put Kipps URLs/tokens in the dashboard bundle.
- Do not add business logic to FastAPI route handlers or React components.
- Do not call Kipps from the dashboard or from any route/job directly; use
  `packages/kipps-client`.
- Do not treat unverified Kipps shapes as facts.
- Do not inline Kipps request/response shapes in a route, service, job, or test;
  define them under `packages/kipps-client/schemas/` after verification.
- Do not create another global data store outside `packages/db`.
- Do not commit `.env` files or real credentials.
