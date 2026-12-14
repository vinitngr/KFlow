# Architecture

## System context

```
                     WhatsApp
                        │
                        ▼
┌───────────────────────────────────────────────┐
│ Kipps.ai                                      │
│ • WhatsApp channel + templates                │
│ • Conversational AI                           │
│ • Calls KFlow tools when it needs an action   │
│ • Event/webhook delivery (shape TBD)          │
└───────────────┬───────────────────────────────┘
                │  tool calls / events (inbound)
                │  REST calls (outbound)
                ▼
┌───────────────────────────────────────────────┐
│ KFlow API — FastAPI (single organisation)     │
│ • Tool endpoints for Kipps                    │
│ • Admin API for the dashboard                 │
│ • Jobs: reminders, nudges, sweeper, polling   │
│ • packages/core rules + packages/db           │
│ • packages/kipps-client (outbound)            │
└───────────────┬───────────────────────────────┘
                │  admin API (JSON over HTTP)
                ▼
┌───────────────────────────────────────────────┐
│ KFlow dashboard — Next.js                     │
│ • UI only: views, forms, charts               │
│ • No business rules, no Kipps calls           │
└───────────────────────────────────────────────┘
```

The dashboard is a separate app and could be deployed separately. The API is
the only component with business logic, persistence, and Kipps credentials.

### Responsibility split

| Concern | Owner |
| --- | --- |
| WhatsApp connection, message delivery, templates | Kipps |
| Conversational AI, intent, summaries, tool selection | Kipps |
| Tool execution and business rules | KFlow API (`apps/api` + `packages/core`) |
| Orders, courses, progress, refunds, demand | KFlow API |
| Team routing, escalation, SLA, broadcasts | KFlow API |
| Admin UI and team access | KFlow dashboard (`apps/dashboard`) |
| Persistence of business records | `packages/db` |

KFlow never talks to WhatsApp directly. It asks Kipps to send.

## The two directions of traffic

### Inbound — Kipps → KFlow

1. **Tool calls** — Kipps posts to `POST /api/kipps/tools` when the AI needs a
   business action (`lookup_order`, `create_refund_request`, …).
2. **Events** — Kipps posts to `POST /api/kipps/events` for message/status/call
   lifecycle updates.

Both are server-to-server, authenticated with the Kipps key or HMAC signature,
and documented in `docs/kipps/tools-api.md` and `docs/kipps/events-api.md`.
The HTTP paths are the public contract; they are served by the FastAPI app.

### Outbound — KFlow → Kipps

> Kipps' outbound API is **not documented yet**. The capability list below is
> ours; the endpoint paths and payloads stay `TBD` until Kipps confirms them.
> See `docs/kipps/client-api.md` and `docs/kipps/discovery-log.md`.

1. **Send messages** — text, template, media. Kipps endpoint **TBD**.
2. **Read conversations** — list/get, mark read. Kipps endpoints **TBD**.
3. **Voice calls** — place a call via Kipps Voice. Kipps endpoint **TBD**.
4. **Admin actions** — the dashboard calls the KFlow admin API, which uses
   `packages/kipps-client`.

Outbound calls are documented in `docs/kipps/client-api.md` and
`docs/kipps/sending-messages.md`.

## Layers

| Layer | Location | May import | Must not import |
| --- | --- | --- | --- |
| Dashboard pages | `apps/dashboard/app/**` | `components`, `hooks`, `lib` | server secrets, Kipps, Python |
| Dashboard components | `apps/dashboard/components/` | `hooks`, `lib` | `packages/kipps-client`, API internals |
| Dashboard client state | `apps/dashboard/hooks/` | `lib`, pure helpers | server-only config |
| API routers | `apps/api/src/kflow_api/routes/**` | `packages/core`, `packages/db`, `packages/shared`, `packages/kipps-client`, `plugins` | dashboard code |
| API jobs | `apps/api/src/kflow_api/jobs/` | `packages/core`, `packages/db`, `packages/kipps-client` | dashboard code |
| API plugins | `apps/api/src/kflow_api/plugins/` | stdlib, FastAPI, `packages/shared` | business rules |
| Shared contracts | `packages/shared/` | stdlib only | FastAPI apps, dashboard components |
| Core rules | `packages/core/` | `packages/shared` (types only) | FastAPI, Kipps, DB, UI |
| Persistence | `packages/db/` | `packages/core`, `packages/shared` | FastAPI routes, Kipps, UI |
| Kipps integration | `packages/kipps-client/` | `packages/shared` | `apps/`, `packages/core`, `packages/db` |

Dependency direction always points **inward** toward `packages/core` (rules) and
`packages/shared` (contracts). The dashboard depends on the API only over HTTP,
never by importing it.

## Target folder structure

```
kflow/
├─ apps/
│  ├─ dashboard/                 # Next.js. UI only.
│  │  ├─ app/
│  │  │  ├─ (app)/
│  │  │  │  ├─ page.tsx
│  │  │  │  ├─ chats/ refunds/ demand/ courses/ broadcast/
│  │  │  │  ├─ team/ activity/ settings/ routing/
│  │  │  │  └─ admin/...
│  │  │  └─ login/
│  │  ├─ components/
│  │  │  └─ shell/ views/ modals/ ui/
│  │  ├─ hooks/
│  │  │  ├─ kflow/               # provider + domain slices
│  │  │  ├─ use-kflow.tsx        # stable re-export
│  │  │  └─ use-auth.tsx
│  │  ├─ lib/                    # UI types, helpers, demo data
│  │  └─ package.json
│  └─ api/                       # FastAPI (Python, src layout)
│     ├─ src/kflow_api/
│     │  ├─ routes/tools/       # one file per Kipps tool
│     │  │  ├─ lookup_order.py
│     │  │  ├─ create_refund_request.py
│     │  │  ├─ get_refund_status.py
│     │  │  ├─ search_courses.py
│     │  │  ├─ join_waitlist.py
│     │  │  ├─ escalate_conversation.py
│     │  │  └─ send_whatsapp_message.py
│     │  ├─ routes/admin/       # dashboard/admin API
│     │  ├─ routes/kipps.py     # tools manifest/execute + events wiring
│     │  ├─ jobs/               # reminders, nudges, sweeper, polling
│     │  ├─ plugins/            # auth, logging, errors
│     │  └─ schemas/            # Pydantic request/response models
│     ├─ tests/
│     ├─ pyproject.toml
│     └─ requirements.txt
├─ packages/
│  ├─ kipps-client/              # typed wrapper: send, templates, conversations
│  ├─ core/                      # PURE rules: policy, state machines,
│  │                             # matching, 24h window, caps, routing
│  ├─ db/                        # persistence schema, migrations, seed
│  └─ shared/                    # wire schemas/types shared by dashboard + api
├─ docs/
│  ├─ architecture.md
│  ├─ diagrams/
│  ├─ tool-contracts.md
│  ├─ kipps-setup.md
│  └─ kipps/
├─ kipps-config/                 # system prompt, function JSON, templates, KB
├─ scripts/                      # first-hour API test, demo reset, demo clock
├─ .env.example
└─ README.md
```

Folder names for the API are fixed by the project brief; concrete entrypoint
and module file names are **TBD** until the scaffold is written. Folders that
are not built yet contain only `.gitkeep`.

### Stack decisions still open

- `packages/db` was proposed with Prisma, but the API is Python/FastAPI. Choose
  a Python-compatible DB layer (e.g. SQLAlchemy/Alembic) or make a deliberate
  exception. **Not decided.**
- `packages/shared` was proposed with Zod, which is TypeScript-only. For a
  Python API, prefer generating types from the OpenAPI schema or maintaining
  typed models on both sides. **Not decided.**
- `packages/kipps-client` follows the API language (Python) unless the team
  chooses a separate service. **Not decided.**

## Data flow: a refund request raised by the AI

```
Learner ──WhatsApp──▶ Kipps AI
                       │
                       │ POST /api/kipps/tools
                       │ { tool: "create_refund_request", arguments: {...} }
                       ▼
                 FastAPI route (apps/api/routes/tools)
                  1. plugin: verify key/HMAC
                  2. validate input schema
                  3. call packages/core policy
                  4. persist via packages/db
                       │
                       ▼
              { ok: true, result: { refundId, status, nextStep } }
                       │
                       ▼
                 Kipps AI replies to learner
                       │
                       ▼
              KFlow admin sees the claim
```

## Data flow: the team sends a WhatsApp message

```
Dashboard ──POST admin API──▶ FastAPI admin route
                               1. auth
                               2. validate
                               3. packages/kipps-client.send_text()
                                      │
                                      ▼
                                 Kipps API (endpoint TBD)
                                      │
                                      ▼
                                    WhatsApp
```

The dashboard never holds a Kipps token and never calls Kipps directly.

## Single-organisation access model

- No tenant resolution anywhere.
- One Kipps workspace per deployment (`KIPPS_WORKSPACE_ID` is config).
- Two kinds of access:
  1. **People** — team members using the dashboard. Sign-in and roles are an
     API concern; the demo uses an email-based mock login and the `Member` role
     field.
  2. **Systems** — Kipps calling KFlow. Verified with the tool key/HMAC; never
     with a user session.
- Roles (`Admin`, `Sales`, `Support`, `Success`, `Billing`) are workspace-wide.
  There is no per-tenant scoping.

## Source of truth

Today there are two data worlds:

1. The demo dashboard uses `apps/dashboard/lib/mock-data.ts` + React state
   (`apps/dashboard/hooks/use-kflow.tsx`).
2. The future API needs server-side data in `packages/db`.

Plan: implement the API and a persistence adapter in `packages/db`, then wire
the dashboard to call the API. Until then, document that dashboard changes are
demo-only and server tools do not see them.

**One set of policies.** Refund policy and routing logic move to
`packages/core` and are used by the API. The dashboard renders results; it does
not re-implement rules.

## API conventions

- Success: `2xx` with `{ "ok": true, ... }`.
- Failure: matching status code with
  `{ "ok": false, "error": { code, message, requestId, details? } }`.
- Stable error codes: `BAD_REQUEST`, `VALIDATION_ERROR`, `UNAUTHORIZED`,
  `FORBIDDEN`, `NOT_FOUND`, `CONFLICT`, `RATE_LIMITED`, `CONFIG_ERROR`,
  `UPSTREAM_ERROR`, `UPSTREAM_TIMEOUT`, `INTERNAL_ERROR`.
- Include `x-request-id` in responses. Accept inbound `x-request-id` for
  correlation.
- Side-effecting endpoints accept/emit idempotency keys.

## File-size and structure policy

- Target < 300 lines per module; **400 is the hard ceiling**.
- Split by responsibility, not by line count.
- One exported concept per file where practical.
- Large files to split (see `docs/refactor-plan.md`), all in the dashboard:
  - `apps/dashboard/hooks/use-kflow.tsx`
  - `apps/dashboard/lib/mock-data.ts`
  - `apps/dashboard/components/views/settings-view.tsx`
  - `apps/dashboard/components/modals/course-modal.tsx`

## Observability

- Structured logs with redaction, implemented in `apps/api/plugins/`.
- Log request id, tool name, duration, outcome, and upstream status.
- Never log tokens, full authorization headers, or raw customer PII payloads.
- A health endpoint reports whether inbound/outbound Kipps config is present
  (booleans only, never secret values).
