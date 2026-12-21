# Authentication, bootstrap, and roles

## First-run owner claim (Rancher-style)

No admin credentials live in env. On a fresh database the API prints a one-time
claim URL to the log; the token is persisted so restarts reuse the same URL.

```mermaid
sequenceDiagram
  autonumber
  participant Op as Operator
  participant A as FastAPI boot
  participant D as SQLite
  participant B as Browser

  A->>D: Any Owner yet?
  alt no owner, no pending claim
    A->>D: Persist random claim token (or KFLOW_BOOTSTRAP_TOKEN)
    A-->>Op: Log claim URL<br/>http://localhost:3000/setup-owner?token=...
  else no owner, claim pending
    A-->>Op: Reprint same claim URL
  end
  Op->>B: Open claim URL
  B->>A: GET /api/auth/claim-owner?token=...
  A-->>B: Claim form
  B->>A: POST /api/auth/claim-owner<br/>{ token, name, email, password }
  A->>D: Create Owner (argon2 hash), consume token, open session
  A-->>B: Set HttpOnly session cookie
  Note over A,D: Later boots see the Owner and delete any pending token
```

## Signed-in requests

```mermaid
flowchart LR
  Browser["Browser"] -->|"cookie: kflow_session"| Proxy["Next.js proxy.ts"]
  Proxy -->|"GET /api/auth/me"| API["FastAPI"]
  API -->|"valid session?"| Auth{"Auth check"}
  Auth -->|"yes"| Page["Render app page"]
  Auth -->|"no"| Login["Redirect /login?next=..."]
  Page -->|"/api/admin/* fetch"| Admin["AdminAuthMiddleware + require role"]
  Admin --> Service["Admin service"]
```

- Session tokens are opaque random strings; only their SHA-256 hash is stored.
- Cookies are `HttpOnly`, `SameSite=Lax`; secure by default in production.
- Every `/api/admin/*` request is checked by middleware **and** the route's
  role dependency.
- Password reset revokes all existing sessions.
- Kipps tool endpoints use a separate credential: hashed API keys in DB
  (`kflow_live_…` shown once), verified before parsing business input.

## Roles

```mermaid
flowchart TB
  Owner["Owner — claimed first account, untouchable"] --> Admin["Admin — manage team, settings, catalog"]
  Admin --> Manager["Manager — day-to-day ops"]
  Manager --> Member["Member — workspace access, read-only settings"]
```

Invites and role changes live in **Admin → Team** (`/api/admin/team`). Settings
tabs are admin-writable and read-only for members; Account settings are
self-service for every user.
