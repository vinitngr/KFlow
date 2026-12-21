# System context

Who talks to whom, and what lives where.

```mermaid
flowchart LR
  Learner(["Learner on WhatsApp"])

  subgraph Kipps["Kipps.ai"]
    KippsAI["WhatsApp channel<br/>+ conversational AI"]
  end

  subgraph KFlow["KFlow — one organisation, one workspace"]
    Dashboard["Next.js dashboard<br/>UI only"]
    API["FastAPI API<br/>auth · admin · tools · webhooks"]
    Core["packages/core<br/>pure domain rules"]
    DB[("packages/db<br/>SQLite")]
    Email["packages/email<br/>console sender / Brevo"]
    Payments["packages/payments<br/>Razorpay test adapter"]
  end

  Razorpay(["Razorpay<br/>test mode"])
  Inbox(["Team inbox"])

  Learner <-->|"messages"| KippsAI
  KippsAI -->|"tool calls<br/>POST /api/tools/* · API key"| API
  KippsAI -.->|"events (payload TBD)"| API
  API -.->|"contacts & tag mirror<br/>verified API"| KippsAI
  API -.->|"send messages / voice<br/>TBD — not invented"| KippsAI

  Dashboard -->|"/api/admin/*<br/>session cookie"| API
  API --> Core
  API --> DB
  API --> Email
  API --> Payments
  Payments <-->|"payment links"| Razorpay
  Razorpay -->|"signed webhook<br/>/api/payments/webhook"| API
  Email --> Inbox
  Dashboard -.->|"GET /api/branding/logo"| API
```

## Reading the arrows

- **Solid lines** are implemented paths.
- **Dashed lines** are either best-effort mirrors or **TBD** Kipps outbound
  capabilities. We never invent Kipps endpoints or payloads; see
  [`../kipps/discovery-log.md`](../kipps/discovery-log.md).
- The dashboard only talks to the KFlow API. It never holds Kipps credentials.
- Kipps calls KFlow's tool endpoints with an API key (`Authorization: Bearer`
  or `X-API-Key`).

## Related

- [Architecture layers and packages](./architecture.md)
- [Tool call flow](./tool-call-flow.md)
- [Payment and enrollment flow](./payment-and-enrollment.md)
- [Local and Docker deployment](./deployment.md)
