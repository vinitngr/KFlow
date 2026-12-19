# KFlow

KFlow is the internal operations layer for a WhatsApp-first edtech business.
It sits behind **Kipps.ai**, which owns the WhatsApp conversation and the
conversational AI.

- **Kipps.ai** receives learner messages, replies, understands intent, and
  calls KFlow when it needs a real business action.
- **KFlow** owns courses, orders, refunds, unmet-course demand, team routing,
  escalation, broadcasts, and the admin panel.
- **Single organisation.** No multi-tenancy, no tenant ids. One deployment,
  one team workspace.

## What is in the app today

The Next.js UI is a working demo backed by client-side mock data:

- Overview dashboard
- Conversations inbox with escalation, locks, replies, and voice calls
- Refund review board with a checklist and customer messaging
- Demand signals and waitlists
- Courses, learner progress, files/RAG knowledge
- Broadcasts to audience groups
- Team, activity log, escalation rules, settings

The server integration is planned and documented first:

- FastAPI service for the tool API and admin API (`apps/api`)
- Kipps REST client (`packages/kipps-client`, Kipps' API **TBD**)
- Webhook/event ingestion
- Persistent store and tests

See `docs/README.md` for the full map.

## Stack

- **Dashboard:** Next.js 16 (App Router), React 19, TypeScript (strict),
  Tailwind CSS 4. UI only — no business logic or Kipps calls.
- **API:** FastAPI (Python, `src` layout). Owns the tool API, admin API, jobs,
  and the Kipps integration. Auth (sessions, invites, password reset) is live.
- **Shared packages:** pure rules (`packages/core`), Kipps wrapper
  (`packages/kipps-client`), persistence (`packages/db`, SQLAlchemy), shared
  contracts (`packages/shared`).
- **Package manager (dashboard):** Bun (`bun@1.2.10`).

## Quick start

```bash
# Dashboard
cd apps/dashboard
bun install
bun run dev

# API (second terminal)
cd apps/api
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn kflow_api.main:app --reload --timeout-graceful-shutdown 3
```

Open <http://localhost:3000>. The dashboard proxies `/api/*` to the FastAPI
service on port 8000 (`KFLOW_API_URL`) and locks pages behind the session
cookie. First boot on a fresh database prints a one-time setup URL to the API
log — open it, pick your email + password, and that account becomes the
workspace Owner (Rancher-style; see `docs/development.md`).

The Kipps integration endpoints are still designed-first; see
`docs/kipps/tools-api.md`.

## Project structure

```
kflow/
├─ apps/
│  ├─ dashboard/      Next.js dashboard (UI only)
│  └─ api/            FastAPI: routes/tools, routes/admin, jobs, plugins
├─ packages/
│  ├─ kipps-client/   typed wrapper around Kipps' API
│  ├─ core/           pure business rules (policy, routing, state machines)
│  ├─ db/             persistence schema, migrations, seed
│  └─ shared/         shared wire schemas/types
├─ docs/              architecture, diagrams, contracts, setup
├─ kipps-config/      system prompt, function JSON, templates, KB docs
├─ scripts/           first-hour API test, demo reset, demo clock
├─ .env.example
└─ README.md
```

Empty/new folders carry a `.gitkeep` until they are built out. The target
structure and dependency rules are in `docs/architecture.md`.

## Documentation

- `docs/architecture.md` — layers, data flow, target folders
- `docs/diagrams/` — diagrams (empty for now)
- `docs/tool-contracts.md` — index of tool contracts
- `docs/kipps-setup.md` — how to configure the Kipps side
- `docs/development.md` — setup, conventions, how to add tools
- `docs/domain/edtech.md` — the edtech domain model and policies
- `docs/refactor-plan.md` — safe migration/decoupling order
- `docs/kipps/README.md` — Kipps integration overview
- `docs/kipps/tools-api.md` — the API Kipps calls on us
- `docs/kipps/sending-messages.md` — our send flow; Kipps request shape TBD
- `docs/kipps/client-api.md` — outbound Kipps integration; TBD until they
  provide the real API
- `docs/kipps/events-api.md` — our event receiver; Kipps payloads TBD
- `docs/kipps/discovery-log.md` — verified vs assumed Kipps behaviour

## Status

Demo UI: working. Server integration: documented, not implemented yet.

**Do not invent Kipps' API.** We know Kipps has an API and we hold a token, but
their endpoint paths, payloads, and responses are not documented yet. Our
inbound tool/event contracts are ours and are specified; everything outbound
stays `TBD` in the discovery log until Kipps confirms it.
