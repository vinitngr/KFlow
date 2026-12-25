<p align="center">
  <a href="https://github.com/vinitngr/Kflow"><img src="docs/assets/kflow-logo.svg" alt="KFlow logo" width="84" /></a>
</p>

<p align="center">
  <img src="docs/assets/kflow-banner.svg" alt="KFlow — the business brain behind WhatsApp-first edtech" width="100%" />
</p>

<p align="center">
  <a href="docs/README.md"><img alt="Docs" src="https://img.shields.io/badge/docs-index-0c66e4?style=flat-square" /></a>
  <a href="docs/setup.md"><img alt="Setup" src="https://img.shields.io/badge/setup-guide-22c55e?style=flat-square" /></a>
  <a href="https://excalidraw.com/#json=rpoRsICPfhBDTNddSODY8,RoHX_h0a7eFgPFAWwQiFww"><img alt="Excalidraw board" src="https://img.shields.io/badge/Excalidraw-open%20board-6965db?style=flat-square&logo=excalidraw&logoColor=white" /></a>
  <a href="https://kflowb.orcn.dev/api/tools/docs"><img alt="Swagger UI" src="https://img.shields.io/badge/Swagger-tool%20API-85ea2d?style=flat-square&logo=swagger&logoColor=black" /></a>
  <a href="infra/README.md"><img alt="Docker infra" src="https://img.shields.io/badge/infra-Docker%20Compose-2496ED?style=flat-square&logo=docker&logoColor=white" /></a>
  <a href="apps/dashboard/package.json"><img alt="Next.js" src="https://img.shields.io/badge/Next.js-16-000000?style=flat-square&logo=nextdotjs&logoColor=white" /></a>
  <a href="apps/api/pyproject.toml"><img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-Python%203.12-009688?style=flat-square&logo=fastapi&logoColor=white" /></a>
  <a href="https://github.com/vinitngr/Kflow"><img alt="GitHub" src="https://img.shields.io/badge/GitHub-vinitngr%2FKflow-181717?style=flat-square&logo=github&logoColor=white" /></a>
</p>

# KFlow

> **Kipps is the WhatsApp brain. KFlow is the business brain behind it.**
>
> Single organisation, one workspace. No multi-tenancy, no tenant ids.

**KFlow** is the operations layer behind a WhatsApp-first edtech business.
Kipps.ai handles WhatsApp and the conversational AI; KFlow owns courses,
enrollments, payments, refunds, learner demand, escalations, contacts/tags, and
the team workspace.

| Kipps tools | Dashboard surfaces | Role tiers | Workspaces | Invented Kipps shapes |
| :---: | :---: | :---: | :---: | :---: |
| **14** | **11** | **4** | **1** | **0** |

| Kipps.ai owns | KFlow owns |
| --- | --- |
| WhatsApp channel + message delivery | Courses, batches, syllabus, demos |
| Conversational AI + intent + tool choice | Enrollments + Razorpay test payments |
| Prompt variables (`phone_number`, name, …) | Refunds, demand radar, team routing |
| Contact/tag campaign surface | Admin dashboard, activity, settings, contacts/tags |

## Product snapshots

<p align="center">
  <img src="docs/assets/screenshots/overview.png" alt="KFlow overview dashboard — refunds, requests, demand, and payments" width="100%" />
</p>

| Enrollments | Refunds |
| --- | --- |
| ![Enrollments board](docs/assets/screenshots/enrollments.png) | ![Refund review board](docs/assets/screenshots/refunds.png) |
| **Enrollments** — pending/paid seats, payment links, drop controls | **Refunds** — AI triage → manual review → in process with checklist + lock |
| **Demand radar** | **Settings** |
| ![Demand radar](docs/assets/screenshots/demand.png) | ![Settings payments](docs/assets/screenshots/settings-payments.png) |
| **Demand** — unmet topics, waitlist signals, potential revenue | **Settings** — one hub for policies, payments, email, integrations |
| **Team & escalations** | **Notify — Kipps CMS pools** |
| ![Team escalation notifications](docs/assets/screenshots/escalation-team.png) | ![Notify tag pools and template sync](docs/assets/screenshots/notify-cms.png) |
| **Team** — escalations are routed to the best available teammate by tags, availability, load, and rating; the team is notified in-app and by email | **Notify** — enrollment/refund/demand tags sync to Kipps CMS contact pools for targeted bulk template sends |

### WhatsApp learner journeys

| Course demand and launch notification | Enrollment and payment | Refund request and status |
| --- | --- | --- |
| ![Learner joins a course waitlist and receives a WhatsApp notification when the course launches](docs/assets/screenshots/demand_notification_wapp.png) | ![Learner enrolls through WhatsApp and receives a payment link](docs/assets/screenshots/enroll_payment_wapp.png) | ![Learner requests a refund and checks its status through WhatsApp](docs/assets/screenshots/refund_wapp.png) |
| The learner asks for an unavailable course, joins the waitlist, and receives a launch notification. | The learner asks about the course, enrolls, and receives a payment link and confirmation. | The learner submits a refund request and follows its review and processing status. |

**Settings at a glance** — not just payments:

| Group | Tabs |
| --- | --- |
| **Policies & money** | Refund policy · Enrollment · Payments · Demo classes |
| **Comms & team** | Email delivery · Notifications · Escalations · Kipps Voice (soon) |
| **Workspace** | General · Integrations · Activity · Account |

## Why KFlow exists

WhatsApp-first edtech teams usually run on chat threads, spreadsheets, and
manual follow-ups. KFlow turns those conversations into durable business state
that the team and the AI can both trust.

| Without KFlow | With KFlow |
| --- | --- |
| "Did they pay?" lives in a WhatsApp thread | Orders + signed webhook truth + enrollment board |
| Refund asks are ad-hoc DMs | Policy checks, review board, learner-visible status |
| Unmet course requests disappear in chat | Demand radar aggregates topics and waitlists |
| Escalations are forwarded screenshots | Routed team requests with owners, SLA, email actions |
| Course info lives in docs | Live catalog + batches + syllabus that Kipps can query |

## How it works

```mermaid
flowchart LR
  Learner(["Learner on WhatsApp"]) <--> Kipps["Kipps.ai<br/>WhatsApp channel + conversational AI"]
  Kipps -->|"tool calls · API key<br/>POST /api/tools/*"| API["KFlow API — FastAPI<br/>auth · admin · tools · webhooks"]
  API --> Core["packages/core<br/>pure business rules"]
  API --> DB[("packages/db<br/>SQLite")]
  API --> Email["packages/email"]
  API --> Pay["packages/payments<br/>Razorpay test mode"]
  API -.->|"verified contacts + tag mirror"| Kipps
  Dashboard["KFlow dashboard — Next.js<br/>UI only"] -->|"session cookie<br/>/api/admin/*"| API
```

- **Dashboard is UI only** — calls the KFlow API, never Kipps, never sees secrets.
- **Inbound tool contracts** are ours and implemented under `/api/tools/*`.
- **Kipps outbound** — contacts/tags are mirrored live and template sends are
  implemented through Kipps (including tag-pool broadcasts); send
  text/media/conversations/voice/events remain **TBD**. No invented endpoints.
- **Single org** — one deployment serves one team; no `tenantId` / `workspaceId`
  anywhere in requests or data models.

### A learner's journey

```mermaid
sequenceDiagram
  autonumber
  actor Learner
  participant Kipps as Kipps.ai WhatsApp + AI
  participant API as KFlow API
  participant Dashboard as KFlow dashboard
  Learner->>Kipps: Asks about a course or demo
  Kipps->>API: POST /api/tools/courses/search
  API-->>Kipps: Live courses ranked as compact text
  Kipps->>API: POST /api/tools/enroll_learner
  API-->>Kipps: Pending order + Razorpay test payment link
  Kipps-->>Learner: Replies on WhatsApp with the payment link
  Learner->>Kipps: Pays or asks for a refund
  Kipps->>API: POST /api/tools/check_payment_status
  API-->>Kipps: Webhook-verified payment status
  Kipps->>API: POST /api/tools/create_refund_request
  API-->>Dashboard: Claim appears on the refunds board
  Note over Dashboard: A human reviews and approves
```

## Architecture at a glance

<p align="center">
  <img src="docs/assets/kflow-architecture.svg" alt="KFlow architecture — Kipps tools, FastAPI, services, persistence, and integrations" width="100%" />
</p>

> Editable Mermaid + visual brief: [`ARCHITECTURE.md`](ARCHITECTURE.md) ·
> full whiteboard (payments, refunds, escalations, demand, tools):
> [open the Excalidraw board](https://excalidraw.com/#json=rpoRsICPfhBDTNddSODY8,RoHX_h0a7eFgPFAWwQiFww).

| Package | Responsibility |
| --- | --- |
| `apps/dashboard` | UI only: App Router pages, components, client hooks, wire helpers |
| `apps/api` | Auth, admin API, Kipps tools, webhooks, services, Pydantic schemas |
| `packages/core` | Framework-free rules: refunds, orders, payments, demand, tags, enrollment |
| `packages/db` | SQLAlchemy models + SQLite (`data/kflow.db`), single-org `org_id` anchor |
| `packages/payments` | Provider-neutral gateway + Razorpay test adapter |
| `packages/email` | `EmailSender` protocol, console fallback, Brevo adapter, templates |
| `packages/kipps-client` | Only outbound Kipps boundary (verified contacts/tags) |
| `packages/shared` | Shared TypeScript wire types |
| `kipps-config/` | Prompt, function JSON, templates, KB for Kipps |
| `infra/` | Dockerfiles + Compose stack |

### Stack

| Layer | Choice |
| --- | --- |
| Dashboard | Next.js 16 App Router · React 19 · TypeScript · Tailwind 4 · Bun 1.2.10 |
| API | FastAPI · Pydantic · SQLAlchemy · SQLite (`data/kflow.db`) |
| Payments | Razorpay **test mode** adapter behind a provider-neutral gateway |
| Email | Console fallback + Brevo adapter; provider key configurable in Settings |
| AI channel | Kipps.ai (WhatsApp + conversational AI + tool calling) |
| Packaging | `justfile` for dev/test, Docker Compose in `infra/` |

## What is implemented

| Area | Status | Highlights |
| --- | --- | --- |
| **Auth & team** | ✅ Live | Owner claim bootstrap, sessions, invites, password reset, roles, account sessions |
| **Courses** | ✅ Live | Catalog, batches/calendar, syllabus, files metadata, demos, learners, banners |
| **Enrollments & payments** | ✅ Live | Razorpay **test mode** links, signed webhook, seat-hold/grace/drop policies, Kipps payment tools |
| **Refunds** | ✅ Live | Policy + state machine, dashboard board, Kipps intake/status tools, human approval |
| **Demand radar** | ✅ API + tools | Waitlist dedupe, admin API, wishlist auto-tags; dashboard view still demo |
| **Requests & escalations** | ✅ Live | Team-help inbox, routing, SSE notifications, signed email action links |
| **Contacts & tags** | ✅ Live | Tag UI/API, derived tags, best-effort Kipps contacts/tag mirror |
| **Activity & settings** | ✅ Live | Audit feed, policies, email, Razorpay test keys, API keys, account/sessions |
| **Overview** | ✅ Mixed | Live refunds/requests/enrollments/team/activity; some demo panels remain |
| **Notify / broadcast** | ✅ Live | Tag-pool audience builder (union/intersect), template sync from Kipps, variable preview, bulk WhatsApp template sends |

## Product tour

| Page | What the team does |
| --- | --- |
| **Overview** | See refunds, requests, enrollments, team load, and recent activity |
| **Courses** | Manage batches, calendar, syllabus, files metadata, demos, learners, publish |
| **Enrollments** | Track pending/paid board, payment links, mark-paid, drop seats |
| **Refunds** | Review claims, advance stages, work through the policy checklist |
| **Demand** | Spot unmet-course topics and waitlist entries |
| **Requests** | Work the team-help inbox raised from WhatsApp tools |
| **Notify** | Build tag-pool audiences, sync templates, preview variables, send bulk WhatsApp templates |
| **Team** | Manage roles, invites, skills, capacity, availability |
| **Tags & contacts** | Maintain tags, derived auto-tags, Kipps contact mirror |
| **Activity** | Audit feed of team and integration changes |
| **Settings** | Policies, enrollment, payments, demo classes, email, notifications, escalations, integrations, account |

### 5-minute demo path

| Step | Where | What it proves |
| --- | --- | --- |
| 1 | WhatsApp → Kipps AI | AI searches live courses and calls KFlow tools |
| 2 | Dashboard → Enrollments | Pending order + payment link; paid row flips on webhook |
| 3 | Dashboard → Refunds | Claim lands on the board with policy checklist and lock |
| 4 | Dashboard → Demand | Unmet asks aggregate into topics + waitlist signals |
| 5 | Dashboard → Requests | Escalation is routed, notified over SSE, claimable by email |
| 6 | Dashboard → Settings | Policies, API keys, email, Razorpay test config |

## Tools Kipps can call

API-key protected · typed `{ ok, result }` envelopes · phone-locked learner data ·
Interactive **Swagger UI**: [kflowb.orcn.dev/api/tools/docs](https://kflowb.orcn.dev/api/tools/docs)
(OpenAPI: [`/api/tools/openapi.json`](https://kflowb.orcn.dev/api/tools/openapi.json), full API: [`/api/docs`](https://kflowb.orcn.dev/api/docs)).

<p align="center">
  <img src="docs/assets/kflow-tools.png" alt="KFlow tools map — inputs, tool names, and outputs for all 14 Kipps-callable tools" width="100%" />
</p>

> **Tool map:** inputs → tool → output for all 14 Kipps-callable tools.

| Access rule | Behavior |
| --- | --- |
| **API key required** | Hashed keys via `Authorization: Bearer` or `X-API-Key`, verified before business input |
| **Phone-locked reads** | Learner tools only return data for the conversation's phone; no enumeration |
| **Webhook truth for money** | Payment tools report gateway-confirmed status, never "looks paid" |
| **Idempotent writes** | Retries with the same idempotency key never duplicate enrollments, demos, orders, or requests |
| **Human-only actions** | Refund approval, over-cap demos, attendance, bulk broadcasts stay in the dashboard |

### Discovery & learner context

| Tool | Route | Purpose |
| --- | --- | --- |
| `ping` | `POST /api/tools/ping` | Verify connectivity/auth + inspect payload |
| `search_courses` | `POST /api/tools/courses/search` | Rank up to 5 live courses |
| `get_course` | `POST /api/tools/courses/get` | One section of a live course |
| `get_learner_context` | `POST /api/tools/get_learner_context` | Phone-scoped learner summary |

### Demos, enrollments & payments

| Tool | Route | Purpose |
| --- | --- | --- |
| `request_demo` | `POST /api/tools/request_demo` | Idempotent demo booking |
| `enroll_learner` | `POST /api/tools/enroll_learner` | Enroll + order + payment link |
| `create_order` | `POST /api/tools/create_order` | Link for an existing learner |
| `check_payment_status` | `POST /api/tools/check_payment_status` | Webhook-truth status |
| `regenerate_payment_link` | `POST /api/tools/regenerate_payment_link` | Fresh link within policy |

### Refunds, demand & team

| Tool | Route | Purpose |
| --- | --- | --- |
| `join_waitlist` | `POST /api/tools/waitlist` | Unmet-course demand capture |
| `create_refund_request` | `POST /api/tools/create_refund_request` | Refund claim for review |
| `get_refund_status` | `POST /api/tools/refund_status` | Phone-locked refund status |
| `request_team_help` | `POST /api/tools/team_help` | Durable request for a teammate |
| `escalate_conversation` | `POST /api/tools/escalate_conversation` | Route to best available teammate |

Inputs, policy, examples → [`docs/tools-catalog.md`](docs/tools-catalog.md) ·
[`docs/kipps/tools-api.md`](docs/kipps/tools-api.md) · Kipps artifacts →
[`kipps-config/`](kipps-config/README.md).

## Rules & policies

Defaults live in Settings; the same values drive the dashboard and tools.

| Policy | Default | Effect |
| --- | --- | --- |
| Refund window | 7 days from payment | Claims outside the window need manual review |
| Progress limit | 20% | Higher recorded progress needs manual review |
| High-value gate | ₹10,000 | At/above this goes to manual review |
| Auto-check threshold | 85% | Confidence needed for AI triage |
| Lock TTL | 10 minutes | Idle ownership is released |
| SLA | Per tag | e.g. Refund 15 min, Sales 10 min, Feedback 120 min |
| Routing score | 55% skill · 25% capacity · 20% rating | Picks the best available teammate |

### Refund lifecycle

```mermaid
stateDiagram-v2
  [*] --> AI_TRIAGE: checks pass + score >= threshold
  [*] --> MANUAL_REVIEW: high value / over progress limit / low confidence
  AI_TRIAGE --> MANUAL_REVIEW: review
  AI_TRIAGE --> IN_PROCESS: approve
  AI_TRIAGE --> DECLINED: reject
  MANUAL_REVIEW --> IN_PROCESS: approve
  MANUAL_REVIEW --> DECLINED: reject
  IN_PROCESS --> COMPLETED: settle
  IN_PROCESS --> MANUAL_REVIEW: review
  DECLINED --> MANUAL_REVIEW: reopen
  COMPLETED --> [*]
```

### Roles & access

| Role | Tier | Notes |
| --- | --- | --- |
| **Owner** | Highest | Bootstrapped account; cannot be demoted, disabled, or removed |
| **Admin** | Admin | Manages team, settings, and workspace operations |
| **Agent** | Staff | Chat/resolution staff; can be routed escalations |
| **Mentor** | Least privileged | Can be tagged and routed escalations |

## Security & reliability

| Pillar | How KFlow does it |
| --- | --- |
| **Inbound auth** | Hashed KFlow API keys verified before parsing business input |
| **Signed payments** | Razorpay HMAC-SHA256 over the raw webhook body + event-id replay window + dedupe |
| **Signed actions** | Signed email links for claiming/resolving team requests |
| **Secret hygiene** | Kipps/gateway secrets live server-side only; logs redact tokens and passwords |
| **Idempotency** | Side-effecting tools and payment flows accept idempotency keys |
| **Live updates** | SSE stream for team request/escalation notifications |
| **Failure tolerance** | Local tag writes succeed even when Kipps mirroring is unavailable |
| **No silent failures** | Typed errors + standard API error envelope + structured logs |

## The Kipps boundary

| ✅ Verified | ❌ Still TBD (do not invent) |
| --- | --- |
| Contacts, tags, assignees, custom fields API | Send text / media / conversations list-get-mark-read |
| Send-template API (implemented and wired for broadcasts/updates) | Voice calls + event webhook payloads |
| Prompt variables (`phone_number`, name, email, source, tags) | Conversations list/get/mark-read |
| Kipps calls our tools as intermediate AI layer | Voice calls + event webhook payloads |
| Inbound hashed API-key auth | Sender/workspace headers |

**Rules:** no invented Kipps shapes · all outbound HTTP in `packages/kipps-client/`
· secrets server-side only · verify every inbound call · idempotency keys on
side effects · single org · Kipps API mismatches logged in
[`kipps-config/BUGS.md`](kipps-config/BUGS.md) and
[`docs/kipps/discovery-log.md`](docs/kipps/discovery-log.md).

## Project structure

```text
kflow/
├─ apps/
│  ├─ dashboard/        Next.js dashboard (UI only)
│  └─ api/              FastAPI: routes/admin, routes/tools, services, plugins, schemas, tests
├─ packages/            core · db · payments · email · kipps-client · shared
├─ docs/                setup, architecture, diagrams, domain, contracts, Kipps integration
├─ kipps-config/        prompt, tool JSON, templates, KB
├─ scripts/             Kipps smoke/sync + live tool test scripts
├─ infra/               Dockerfiles, docker-compose.yml
├─ justfile             dev/test/docker recipes
└─ .env.example
```

## What's next

| Stage | Items |
| --- | --- |
| **Now / polish** | Wire demand view to live API · replace remaining demo overview panels · trim mock data |
| **Next** | Missed-webhook reconciliation · email send log |
| **Design-dependent** | Refund wishlist tag hook · Meet attendance import · knowledge-base chunking · Alembic migrations |
| **Blocked on Kipps** | Send text/media, conversations, voice, event webhook payloads |
| **Blocked on external** | Razorpay live mode after KYC · Google Meet auto-import |

## Documentation map

| Start here | What it covers |
| --- | --- |
| [`docs/setup.md`](docs/setup.md) | Local + Docker setup, first-run owner claim, env, live checks, troubleshooting |
| [`docs/diagrams/`](docs/diagrams/) | 8 Mermaid diagrams + [live Excalidraw board](https://excalidraw.com/#json=rpoRsICPfhBDTNddSODY8,RoHX_h0a7eFgPFAWwQiFww) + export folder |
| [`docs/README.md`](docs/README.md) | Full docs index (team + Kipps tracks) |
| [`docs/architecture.md`](docs/architecture.md) | System context, layers, dependency rules |
| [`docs/development.md`](docs/development.md) | Commands, env reference, auth, conventions, tests |
| [`docs/tools-catalog.md`](docs/tools-catalog.md) | Every Kipps tool: input, policy, status |
| [`docs/domain/edtech.md`](docs/domain/edtech.md) | Learners, orders, courses, refunds, demand, routing |
| [`docs/domain/tags.md`](docs/domain/tags.md) | Tag ownership + Kipps mirror rules |
| [`docs/payments.md`](docs/payments.md) | Razorpay test flow + policy semantics |
| [`docs/kipps/`](docs/kipps/README.md) | Integration overview, auth, contracts, discovery log |
| [`kipps-config/BUGS.md`](kipps-config/BUGS.md) | Kipps API findings observed during live integration |
| [`docs/TODO.md`](docs/TODO.md) | Current state + what remains |
| [`infra/README.md`](infra/README.md) | Docker Compose usage and troubleshooting |
