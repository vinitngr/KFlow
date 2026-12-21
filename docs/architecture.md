# Architecture

> Visual versions live in [`diagrams/`](./diagrams/): system context,
> architecture layers, tool call flow, payments, data model, auth, demand/tags,
> and deployment. This file is the written reference.

## System context

- **Kipps.ai** owns the WhatsApp channel and conversational AI. It calls KFlow
  tools when the AI needs a business action.
- **KFlow API** (FastAPI) owns business rules, persistence, the admin API, the
  tool API, webhooks, and outbound Kipps contacts/tag mirroring.
- **KFlow dashboard** (Next.js) is UI only. It calls the KFlow admin API over
  HTTP and never holds Kipps/gateway secrets.
- **Single organisation:** one deployment, one workspace. No multi-tenancy.

### Responsibility split

| Concern | Owner |
| --- | --- |
| WhatsApp connection, message delivery, templates | Kipps |
| Conversational AI, intent, summaries, tool selection | Kipps |
| Tool execution and business rules | KFlow API (`apps/api` + `packages/core`) |
| Orders, courses, progress, refunds, demand | KFlow API |
| Team routing, escalation, SLA, broadcasts | KFlow API |
| Admin UI and team access | KFlow dashboard (`apps/dashboard`) |
| Persistence of business records | `packages/db` (SQLAlchemy + SQLite) |

KFlow never talks to WhatsApp directly. Sending messages stays blocked until
Kipps' outbound API is verified.

## The two directions of traffic

### Inbound — Kipps → KFlow

- **Tool calls:** one route per tool under `POST /api/tools/*`
  (`ping`, `courses/search`, `courses/get`, `enroll_learner`, `create_order`,
  `check_payment_status`, `regenerate_payment_link`, `waitlist`,
  `create_refund_request`, `refund_status`, `team_help`, `request_demo`,
  `get_learner_context`, `escalate_conversation`). Authenticated with a hashed
  KFlow API key (`Authorization: Bearer` or `X-API-Key`) before business input
  is parsed. See [`tools-catalog.md`](./tools-catalog.md) and
  [`tools-api.md`](./kipps/tools-api.md).
- **Events:** `POST /api/kipps/events` is a design contract only; the receiver
  is not wired because Kipps' event payload shape is TBD.

### Outbound — KFlow → Kipps

> Only contacts/tags/assignees/custom-fields and prompt variables are
> **verified** (`docs/kipps/discovery-log.md`). Everything else stays TBD.

1. **Contacts/tag mirror** — best-effort sync in `packages/kipps-client` using
   the verified contacts API (read-merge-PATCH preserves foreign tags). Local
   writes succeed even when Kipps is unavailable or unconfigured.
2. **Send messages / read conversations / voice calls** — endpoints and payloads
   **TBD**; do not implement against guesses.
3. **Admin actions** — dashboard calls KFlow admin API; only the API may call
   Kipps through `packages/kipps-client`.

## Layers

| Layer | Location | May import | Must not import |
| --- | --- | --- | --- |
| Dashboard pages | `apps/dashboard/app/**` | `components`, `hooks`, `lib` | server secrets, Kipps, Python |
| Dashboard components | `apps/dashboard/components/` | `hooks`, `lib`, UI primitives | `packages/kipps-client`, API internals |
| Dashboard client state | `apps/dashboard/hooks/` | `lib`, pure helpers | server-only config |
| API routers | `apps/api/src/kflow_api/routes/**` | `plugins`, `schemas`, `services`, `packages/*` | dashboard code |
| API services | `apps/api/src/kflow_api/services/**` | `packages/core`, `packages/db`, `packages/*`, `schemas` | route handlers |
| API plugins | `apps/api/src/kflow_api/plugins/` | stdlib, FastAPI, `packages/db` | business rules |
| Shared contracts | `packages/shared/` | stdlib/types only | FastAPI apps, dashboard components |
| Core rules | `packages/core/` | stdlib only | FastAPI, Kipps, DB, UI |
| Persistence | `packages/db/` | SQLAlchemy, `packages/core` | FastAPI routes, Kipps, UI |
| Kipps integration | `packages/kipps-client/` | httpx + own schemas | `apps/`, `packages/core`, `packages/db` |

Dependency direction always points inward toward `packages/core` (rules).
The dashboard depends on the API only over HTTP, never by importing it.

## Repository structure (current)

```text
kflow/
├─ apps/
│  ├─ dashboard/              # Next.js UI only (App Router, components, hooks, lib)
│  └─ api/                    # FastAPI (src layout)
│     ├─ src/kflow_api/
│     │  ├─ bootstrap.py      # create_app(), middleware, router registration
│     │  ├─ main.py           # uvicorn entrypoint
│     │  ├─ config.py         # KFLOW_* / KIPPS_* settings from repo-root .env
│     │  ├─ routes/auth.py, account.py, branding.py, payments.py,
│     │  │  escalation_actions.py
│     │  ├─ routes/admin/     # dashboard/admin API (session auth + roles)
│     │  ├─ routes/tools/     # one file per Kipps tool (API key auth)
│     │  ├─ services/         # orchestration + serializers
│     │  ├─ schemas/          # Pydantic request/response models
│     │  └─ plugins/          # auth middleware, errors, logging, request context
│     ├─ tests/
│     └─ requirements.txt
├─ packages/
│  ├─ core/                   # pure rules: refunds, orders, payments, demand,
│  │                          # enrollment, tags, escalations, phone, progress
│  ├─ db/                     # SQLAlchemy models + session (SQLite)
│  ├─ payments/               # provider-neutral gateway + Razorpay test adapter
│  ├─ email/                  # EmailSender protocol, console + Brevo adapters
│  ├─ kipps-client/           # only outbound Kipps boundary (contacts/tags SDK)
│  └─ shared/                 # shared TS wire types
├─ docs/                      # architecture, diagrams, domain, contracts, setup
├─ kipps-config/              # prompt, function JSON, templates, KB
├─ scripts/                   # Kipps smoke/sync + live tool tests
├─ infra/                     # Dockerfiles + docker-compose.yml
├─ justfile                   # dev/test/docker recipes
├─ .env.example
└─ README.md
```

### Resolved stack decisions

- **Persistence:** Python SQLAlchemy + SQLite (`data/kflow.db`), with small
  idempotent boot-time column patches for dev databases. Alembic is future work.
- **Shared contracts:** Pydantic models in `apps/api/src/kflow_api/schemas/` are
  the API source of truth; `packages/shared/` holds minimal shared TypeScript
  wire types. Wire JSON stays `camelCase`; map snake_case DB columns at the
  boundary.
- **Kipps client:** Python package under `packages/kipps-client/`.
- **Dashboard:** Next.js 16 App Router, React 19, TypeScript strict, Tailwind 4,
  Bun 1.2.10.

## Data flow: a refund request raised by the AI

See [`diagrams/tool-call-flow.md`](./diagrams/tool-call-flow.md).

```text
Learner ──WhatsApp──▶ Kipps AI
                       │
                       │ POST /api/tools/create_refund_request
                       │ Authorization: Bearer <KFlow API key>
                       │ { phone, courseId/orderId, reason, idempotencyKey? }
                       ▼
                 FastAPI tool route (routes/tools/create_refund_request.py)
                  1. verify API key + tool identity
                  2. validate Pydantic input
                  3. apply packages/core refund policy
                  4. persist via services + packages/db
                       │
                       ▼
              { ok: true, result: { summary, data } }
                       │
                       ▼
                 Kipps AI replies to learner
                       │
                       ▼
              KFlow admin sees the claim in the Refunds board
```

## Data flow: the team sends a WhatsApp message

```text
Dashboard ──POST admin API──▶ FastAPI admin route
                               1. session + role auth
                               2. validate
                               3. packages/kipps-client.send_text()   [NOT BUILT]
                                      │
                                      ▼
                                 Kipps API (endpoint TBD)
                                      │
                                      ▼
                                    WhatsApp
```

The dashboard never holds a Kipps token and never calls Kipps directly. The
Notify/broadcast screen is an audience builder until Kipps' send API is
verified.

## Single-organisation access model

- No tenant resolution anywhere; no `tenantId`/`workspaceId` on the wire.
- Every table except `organizations` carries `org_id` (FK to `organizations`)
  defaulting to the seeded default org (id = 1); new rows always use it.
- Two kinds of access:
  1. **People** — team members using the dashboard. Email/password sessions
     owned by FastAPI, validated server-side in `apps/dashboard/proxy.ts`.
     Roles: **Owner** (claimed first account, untouchable) > **Admin** >
     **Manager** > **Member**.
  2. **Systems** — Kipps calling KFlow tools. Verified with a hashed API key
     (`kflow_live_…`), never with a user session. Inbound tool calls never have
     dashboard user sessions.

## Source of truth

- **API-backed:** auth/team/settings/branding, courses, contacts/tags,
  enrollments/payments, refunds, requests, escalations/notifications, activity,
  and the admin API for demand (the demand dashboard view still reads demo
  data).
- **Mixed/demo:** Overview mixes live requests/enrollments/refunds/team/activity
  with some demo panels; Notify composer is UI-only pending Kipps send.
- **Mock data:** `apps/dashboard/lib/mock-data.ts` + `hooks/use-kflow.tsx` for
  the remaining demo-only areas; remove domain by domain as views are wired.
- **One set of policies:** domain rules live in `packages/core` and are enforced
  by the API; the dashboard renders results and never re-implements rules.

## API conventions

- Tool success: `{ "ok": true, "result": ... }`; tool failure:
  `{ "ok": false, "error": { code, message, requestId, details? } }`.
- Admin API returns typed resource models with standard HTTP status codes and
  the same error envelope on failure.
- Stable error codes: `BAD_REQUEST`, `VALIDATION_ERROR`, `UNAUTHORIZED`,
  `FORBIDDEN`, `NOT_FOUND`, `CONFLICT`, `RATE_LIMITED`, `CONFIG_ERROR`,
  `UPSTREAM_ERROR`, `UPSTREAM_TIMEOUT`, `INTERNAL_ERROR`.
- Include `x-request-id` in responses; accept inbound `x-request-id` for
  correlation.
- Side-effecting endpoints accept/emit idempotency keys.

## File-size and structure policy

- Target < 300 lines per module; **400 is the hard ceiling**.
- Split by responsibility, not by line count.
- One exported concept per file where practical.
- Remaining large files to split (see `docs/refactor-plan.md`), in the
  dashboard: `hooks/use-kflow.tsx`, `lib/mock-data.ts`,
  `components/views/settings-view.tsx`.

## Observability

- Structured logs with redaction in `apps/api/src/kflow_api/plugins/logging.py`
  (dev lines or JSON in production; request path logged without query string).
- Log request id, method/path, status, duration; tool identity context.
- Never log tokens, full authorization headers, or raw customer PII payloads.
- `/health` is liveness; `/api/admin/health` reports config presence as booleans
  (never secret values).
