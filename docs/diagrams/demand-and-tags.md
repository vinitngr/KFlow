# Demand capture and tag sync

How an unmet ask from WhatsApp becomes a demand signal, a dashboard topic, and
an optional Kipps contact tag.

```mermaid
sequenceDiagram
  autonumber
  participant K as Kipps agent
  participant A as KFlow API
  participant Core as packages/core demand rules
  participant DB as SQLite
  participant KC as packages/kipps-client

  K->>A: POST /api/tools/waitlist<br/>{ phone, topic, preferredMode, budgetMax, notes }
  A->>A: Verify API key + validate input
  A->>DB: Find-or-create contact by phone
  A->>Core: Normalize topic + dedupe rules
  Core-->>A: matching topic or new topic
  A->>DB: Upsert demand_topic + one entry per learner/topic<br/>bump ask_count / interest
  A->>DB: Auto-tag contact with wishlist tag
  A->>KC: Best-effort tag mirror (read-merge-PATCH)
  KC-->>A: ok or failure (local write still succeeds)
  A-->>K: { ok: true, summary: "Added to waitlist..." }
```

## Tag ownership

```mermaid
flowchart LR
  Facts["Business facts<br/>enrollment · unpaid order · demand · refund"] --> Derived["Derived tags<br/>in KFlow DB"]
  Admin["Manual tags<br/>Admin → Tags & contacts"] --> Derived
  Derived -->|"best-effort mirror"| Kipps["Kipps contacts tags"]
  Kipps -->|"pull unknown tags"| Derived
  Derived -->|"never owns state"| Facts
```

- KFlow's database is the source of truth for tags and assignments.
- Kipps' contact PATCH replaces the whole tag array, so KFlow reads, merges,
  and patches to preserve foreign tags.
- Mirrors are failure-tolerant: local writes never fail because Kipps is down
  or unconfigured (`KIPPS_API_TOKEN` empty disables mirroring).
- Admin API: `/api/admin/tags`, `/api/admin/contacts`, sync triggers under
  `/api/admin/contacts/sync`.

See [`../domain/tags.md`](../domain/tags.md) and
[`../kipps/contacts-api.md`](../kipps/contacts-api.md).
