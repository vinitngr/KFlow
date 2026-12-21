# KFlow — Detailed Architecture Diagram

> Source-of-truth Mermaid for a polished architecture visual (Claude / Excalidraw
> / Figma). The high-level README diagram is in [`README.md`](./README.md#architecture-at-a-glance);
> written reference is in [`docs/architecture.md`](./docs/architecture.md).

## Diagram

```mermaid
flowchart TB
  Learner["👤 Learner<br/>on WhatsApp"]
  TeamMember["👩‍💻 KFlow team member<br/>Owner · Admin · Agent · Mentor"]

  subgraph Kipps["Kipps.ai — WhatsApp brain (external, Kipps-owned)"]
    direction LR
    WA["WhatsApp channel<br/>Kipps-managed<br/>conversation + message delivery"]
    AI["Conversational AI<br/>intent · answers · tool choice<br/>prompt vars: phone_number, name, email, tags"]
    Agent["Agent tool calls<br/>POST /api/tools/*<br/>Authorization: Bearer kflow_live_…"]
    KippsContacts["Kipps contacts/tags API<br/>verified: contacts, tags, assignees, custom fields"]
    KippsTBD["Kipps outbound APIs<br/>send · templates · conversations · voice · events<br/>TBD — do not invent"]
    WA <--> AI
    AI --> Agent
  end

  Learner <--> WA

  subgraph Dashboard["KFlow dashboard — Next.js (apps/dashboard) — UI only"]
    direction LR
    Pages["Pages<br/>Overview · Courses · Enrollments · Refunds · Demand<br/>Requests · Notify · Team · Tags & contacts · Activity · Settings"]
    Client["React hooks + fetch helpers<br/>session cookie only · no secrets"]
    Pages <--> Client
  end
  TeamMember <--> Pages

  subgraph API["KFlow API — FastAPI (apps/api)"]
    direction TB

    Auth["🔐 Inbound auth plugin<br/>verify hashed KFlow API key before parsing input<br/>phone-lock check · request id · redacted logs"]
    AdminAuth["🔐 Session auth + role ladder<br/>Owner → Admin → Agent → Mentor"]
    Router["Tool routes — one file per tool<br/>validate Pydantic input → call service → typed response"]

    subgraph Tools["Kipps-callable tools (14) — POST /api/tools/*"]
      direction LR

      subgraph Disc["Discovery & learner context"]
        T1["ping<br/>returns: auth OK + redacted headers/body + identity"]
        T2["courses/search<br/>returns: up to 5 live courses — price, seats, next batch, demo hint"]
        T3["courses/get<br/>returns: one section — overview / batches / syllabus / demo"]
        T4["get_learner_context<br/>returns: phone-scoped courses, enrollments, payments, refunds, demand"]
      end

      subgraph Enroll["Demos, enrollments & payments"]
        T5["request_demo<br/>returns: idempotent booking status + session time"]
        T6["enroll_learner<br/>returns: contact + enrollment + pending order + Razorpay link"]
        T7["create_order<br/>returns: payment link; reuses pending/failed order"]
        T8["check_payment_status<br/>returns: webhook-truth order status, paid amount, expiry"]
        T9["regenerate_payment_link<br/>returns: fresh link within policy/cap"]
      end

      subgraph Refunds["Refunds"]
        T10["create_refund_request<br/>returns: claim id + triage status + policy check outcome"]
        T11["get_refund_status<br/>returns: phone-locked claim state + next step"]
      end

      subgraph Demand["Demand"]
        T12["waitlist<br/>returns: merged demand topic + ask count + wishlist tag"]
      end

      subgraph TeamHelp["Team & escalation"]
        T13["team_help<br/>returns: durable request id (idempotent)"]
        T14["escalate_conversation<br/>returns: routed teammate + notification + signed email links"]
      end
    end

    Services["Services layer<br/>orchestration · policy application · serializers"]
    Core["packages/core<br/>pure rules: refunds · orders · payments · demand · enrollment · tags · routing"]
    Schemas["schemas/*<br/>Pydantic wire models (camelCase)<br/>ok/result envelope + standard errors"]
    Plugins["plugins/*<br/>errors · logging · request context · SSE"]
    AdminRoutes["Admin routes<br/>routes/admin/*"]
  end

  Agent -->|"HTTPS + API key"| Auth
  Auth --> Router
  Router --> T1 & T2 & T3 & T4
  Router --> T5 & T6 & T7 & T8 & T9
  Router --> T10 & T11
  Router --> T12
  Router --> T13 & T14
  Router -.->|"typed ok/result envelope → Kipps replies on WhatsApp"| Agent

  T1 & T2 & T3 & T4 --> Services
  T5 & T6 & T7 & T8 & T9 --> Services
  T10 & T11 --> Services
  T12 --> Services
  T13 & T14 --> Services

  Client -->|"/api/admin/* + session cookie"| AdminAuth
  AdminAuth --> AdminRoutes
  AdminRoutes --> Services
  AdminRoutes -.->|"SSE live notifications"| Client

  Services --> Core
  Services --> Schemas
  Services --> Plugins

  subgraph Data["Persistence — packages/db"]
    direction TB
    DB["SQLAlchemy models + named repository functions<br/>single-org org_id anchor (default org 1)"]
    ORM["SQLAlchemy ORM session"]
    SQLite[("SQLite<br/>data/kflow.db — current")]
    Postgres[("PostgreSQL<br/>future migration path")]
    DB --> ORM
    ORM --> SQLite
    ORM -.->|"future"| Postgres
  end
  Services --> DB

  subgraph Integrations["Packages & external integrations"]
    direction TB
    Pay["packages/payments<br/>provider-neutral gateway"]
    Razorpay["Razorpay test mode<br/>payment links + checkout"]
    Webhook["POST /api/payments/webhook<br/>HMAC-SHA256 raw body · event-id replay window · dedupe"]
    Email["packages/email<br/>console fallback / Brevo"]
    TeamInbox["Team inbox<br/>invites · escalations · signed claim/resolve links"]
    KippsClient["packages/kipps-client<br/>only outbound Kipps boundary"]
  end

  Services --> Pay --> Razorpay
  Razorpay -.->|"signed webhook"| Webhook
  Webhook --> Services
  Services --> Email --> TeamInbox
  Services --> KippsClient
  KippsClient -.->|"verified · best-effort mirror"| KippsContacts
  KippsClient -.->|"TBD"| KippsTBD
```

## Prompt for turning this into a polished visual

> Turn this Mermaid into a polished architecture diagram for a GitHub README.
> Keep all nodes and connections; do not add invented endpoints. Layout
> left-to-right: Kipps.ai external → KFlow API auth → 14 tool branches grouped
> by category → services/core → persistence → integrations. Use the banner
> palette (`#09090b`, `#18181b`, `#fafafa`, accents `#22c55e`, `#06b6d4`,
> `#eab308`), small badges for verified/TBD, export wide PNG/SVG
> (~1600–2000px).

## Legend

| Group | Responsibility |
| --- | --- |
| **Kipps.ai** | WhatsApp channel, conversational AI, tool selection, prompt variables |
| **KFlow API** | Inbound auth, 14 tool routes, admin API, services, Pydantic schemas |
| **`packages/core`** | Framework-free business rules (refunds, orders, payments, demand, enrollment, tags, routing) |
| **`packages/db`** | SQLAlchemy models + session over SQLite (`data/kflow.db`); single-org `org_id` anchor |
| **`packages/payments`** | Provider-neutral gateway + Razorpay test-mode adapter |
| **`packages/email`** | Console + Brevo sender, invite/escalation templates |
| **`packages/kipps-client`** | Only outbound Kipps boundary; verified contacts/tags only |
| **Dashboard** | Next.js UI only; calls `/api/admin/*`, never Kipps, never sees secrets |
