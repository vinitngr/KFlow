# `infra/` — running KFlow with Docker

Local Compose stack for the two runtimes:

| Service | Image | Port | What it runs |
| --- | --- | --- | --- |
| `api` | `Dockerfile.api` | `8000` | FastAPI (`uvicorn kflow_api.main:app`) + SQLite volume |
| `dashboard` | `Dockerfile.dashboard` | `3000` | Next.js 16 production build, proxying `/api/*` to `api:8000` |

Both images build from the **repository root** context so the Dockerfiles can
see `packages/` and `apps/` together.

## Quick start

```bash
# from the repository root
docker compose -f infra/docker-compose.yml up --build
```

Then open:

- Dashboard: <http://localhost:3000>
- API health: <http://localhost:8000/health>
- API docs (Swagger): <http://localhost:8000/api/docs>
- Tools docs: <http://localhost:8000/api/tools/docs>

First boot on a fresh volume prints a one-time Owner claim link in the API
logs:

```bash
docker compose -f infra/docker-compose.yml logs -f api
```

Open the printed `http://localhost:3000/setup-owner?token=...` link, pick your
email + password, and you become the workspace Owner.

The dashboard's `KFLOW_API_URL` is `http://api:8000` **inside** the Compose
network; browsers should still use `http://localhost:3000`. Cookies are
`HttpOnly` and issued by the API through the dashboard's `/api/*` rewrite.

## Optional configuration

Pass secrets through your shell or create `infra/.env` (Compose reads it from
the compose file directory):

```bash
# infra/.env — optional
KIPPS_API_TOKEN=...
KIPPS_TOOL_KEY=...
KFLOW_BREVO_API_KEY=...
KFLOW_SESSION_COOKIE_NAME=kflow_session
```

All supported keys are documented in [`../.env.example`](../.env.example).
Notes:

- Razorpay test keys are **not** env vars — set them in
  Dashboard → Settings → Payments.
- `KIPPS_TOOL_KEY` seeds the first API key only when no key exists yet; after
  that, manage keys in Settings → Integrations.
- If you expose the API through a tunnel for Kipps tool calls or Razorpay
  webhooks, set `KFLOW_API_PUBLIC_URL` to the public API URL and
  `KFLOW_PUBLIC_URL` to the public dashboard URL.
- The API reads its env from the process environment inside Compose (the
  repo-root `.env` is not baked into the image; `.dockerignore` excludes it).

## Data, reset, and logs

```bash
# SQLite lives in the named volume `kflow-data` mounted at /app/data
docker volume inspect kflow_kflow-data

# Stop containers, keep data
docker compose -f infra/docker-compose.yml down

# Stop and wipe the database (next boot is a fresh workspace)
docker compose -f infra/docker-compose.yml down -v

# Follow logs
docker compose -f infra/docker-compose.yml logs -f api dashboard

# Rebuild after code/dependency changes
docker compose -f infra/docker-compose.yml up --build
```

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Dashboard redirects to `/login` forever | API healthy? `curl http://localhost:8000/health`; check `api` logs |
| Owner claim link missing | `docker compose ... logs api`; link is printed only while no Owner exists |
| Port already in use | Stop local `just api` / `just web` or change published ports in the compose file |
| Env changes not picked up | Re-run `up` (Compose recreates containers when env changes); for build args add `--build` |
| `docker compose config` error | Validate the file with `docker compose -f infra/docker-compose.yml config` |

## Production notes

This stack is tuned for local demos:

- SQLite on a named volume, `KFLOW_ENV=development`, console email fallback,
  and the Next.js server running with `next start`.
- For a real deployment, set `KFLOW_ENV=production` (secure cookies + JSON
  logs), provide `KFLOW_EMAIL_LINK_SECRET`, terminate TLS in front of the
  dashboard/API, back up the SQLite volume or move to a managed database, and
  replace the dev SQLite bootstrap migrations with Alembic.
- The dashboard image is a full build (not a minimal standalone output bundle);
  good for demos and CI smoke tests, not size-optimized.
