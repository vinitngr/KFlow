# Architecture — monorepo layers

Two runtimes, one direction. Dependencies point inward toward pure rules.

```mermaid
flowchart TB
  subgraph Apps["apps/"]
    subgraph Dashboard["apps/dashboard — Next.js 16 (UI only)"]
      Pages["app/** pages<br/>App Router"]
      Components["components/**<br/>views · modals · shell"]
      Hooks["hooks/**<br/>client state + fetch"]
      Lib["lib/**<br/>wire helpers · types"]
      Pages --> Components --> Hooks --> Lib
    end

    subgraph Api["apps/api — FastAPI"]
      Routes["routes/admin/**<br/>routes/tools/**<br/>routes/auth.py · payments.py"]
      Plugins["plugins/**<br/>auth · errors · logging · request context"]
      Schemas["schemas/**<br/>Pydantic request/response models"]
      Services["services/**<br/>orchestration + serializers"]
      Routes --> Plugins
      Routes --> Schemas
      Routes --> Services
    end
  end

  subgraph Packages["packages/ — Python packages"]
    Core["packages/core<br/>pure rules: refunds, orders,<br/>payments, demand, tags"]
    DB["packages/db<br/>SQLAlchemy models + session"]
    Payments["packages/payments<br/>provider-neutral gateway<br/>+ Razorpay adapter"]
    Email["packages/email<br/>EmailSender protocol<br/>console + Brevo"]
    Kipps["packages/kipps-client<br/>only outbound Kipps boundary<br/>contacts/tags verified"]
    Shared["packages/shared<br/>shared TS wire types"]
  end

  Lib -->|"HTTP JSON /api/*<br/>(proxied by Next.js)"| Routes
  Services --> Core
  Services --> DB
  Services --> Payments
  Services --> Email
  Services --> Kipps
  Lib -.->|"types only"| Shared
```

## Dependency rules

| Layer | May import | Must not import |
| --- | --- | --- |
| Dashboard pages/components | `components`, `hooks`, `lib` | Python, Kipps, server secrets |
| API routes | `plugins`, `schemas`, `services`, `packages/*` | dashboard code |
| API services | `packages/core`, `packages/db`, `packages/*`, `schemas` | FastAPI route handlers |
| `packages/core` | stdlib only | FastAPI, SQLAlchemy, Kipps, UI |
| `packages/db` | SQLAlchemy, `packages/core` | FastAPI, Kipps, UI |
| `packages/kipps-client` | httpx + own schemas | `apps/`, `packages/db`, `packages/core` |

## Where things live

- **API entrypoint:** `apps/api/src/kflow_api/bootstrap.py` (`create_app()`),
  `main.py` (uvicorn).
- **Auth:** sessions in `packages/db/auth.py`; middleware + dependencies in
  `apps/api/src/kflow_api/plugins/`; Next.js `proxy.ts` validates the cookie
  server-side before rendering app pages.
- **Domain rules:** `packages/core/src/kflow_core/` (refunds, orders, payments,
  demand, enrollment, tags, escalations, phone, progress).
- **Persistence:** `packages/db/src/kflow_db/` (SQLAlchemy, SQLite by default,
  small pragma-based dev migrations at boot in `bootstrap.py`).
- **Kipps boundary:** `packages/kipps-client/` only. Tool routes are ours;
  outbound sends/events stay **TBD** until Kipps confirms them.
- **Config:** `.env` at repo root, read by `apps/api/src/kflow_api/config.py`.

## Code conventions that matter

- Files stay focused: target under 300 lines, hard ceiling 400.
- Wire JSON is `camelCase`; Python is `snake_case` mapped at the boundary.
- Routes stay thin: parse → auth → service → typed response model.
- One topic per doc; contracts in `docs/`, artifacts for Kipps in `kipps-config/`.
- Never invent a Kipps outbound endpoint or payload.
