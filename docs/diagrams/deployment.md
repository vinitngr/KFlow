# Local and Docker deployment

## Local development (two processes)

```mermaid
flowchart LR
  Dev["Developer browser"] -->|"http://localhost:3000"| Dash["Next.js dev server<br/>apps/dashboard"]
  Dash -->|"/api/* rewrite + proxy.ts fetch"| API["FastAPI / uvicorn<br/>http://localhost:8000"]
  API --> DB[("data/kflow.db")]
  API -.->|"optional contacts mirror"| Kipps["Kipps API"]
  API -.->|"optional email"| Brevo["Brevo API"]
  API -.->|"webhook (tunnel for live test)"| Razorpay["Razorpay"]
```

Start both from the repo root:

```bash
just api-install && just web-install
just api    # terminal 1 — http://localhost:8000
just web    # terminal 2 — http://localhost:3000
```

## Docker Compose

`infra/docker-compose.yml` builds both apps from the repo root context.

```mermaid
flowchart LR
  Browser["Browser"] -->|"localhost:3000"| Web["dashboard container<br/>Next.js production build"]
  Web -->|"KFLOW_API_URL=http://api:8000"| Api["api container<br/>uvicorn :8000"]
  Api --> Vol[("named volume<br/>kflow-data → /app/data")]
  Browser -.->|"localhost:8000<br/>/api/docs · /health"| Api
```

```bash
docker compose -f infra/docker-compose.yml up --build
```

- Dashboard: <http://localhost:3000>
- API docs: <http://localhost:8000/api/docs>
- First boot prints the owner claim link in the API logs:
  `docker compose -f infra/docker-compose.yml logs -f api`
- The SQLite database survives `down`/`up` in the `kflow-data` volume.
- Kipps credentials and other optional settings can be exported in the shell
  or placed in `infra/.env` (Compose substitutes them from the environment).
- For live Razorpay webhooks or Kipps tool calls during a local demo, expose
  the API through a tunnel (e.g. `cloudflared`) and set `KFLOW_API_PUBLIC_URL`
  and `KFLOW_PUBLIC_URL` accordingly.

See [`../../infra/README.md`](../../infra/README.md) for details.
