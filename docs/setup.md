# Setup and running KFlow

This guide covers local development, Docker Compose, environment variables,
first-run setup, and troubleshooting. For framework/package internals and
conventions see [`development.md`](./development.md); for Docker details see
[`../infra/README.md`](../infra/README.md).

## Prerequisites

- **Node.js 20+**
- **Bun 1.2.10** (pinned in `apps/dashboard/package.json`)
- **Python 3.11+** (developed on 3.12)
- [`just`](https://github.com/casey/just) (optional, for helper recipes)
- Docker + Docker Compose (optional, only for the container route)

## Local setup (two processes)

```bash
# 1. Environment — optional for a first demo because defaults work locally
cp .env.example .env

# 2. Install once
just api-install
just web-install

# 3. Run both servers (two terminals)
just api    # FastAPI  → http://localhost:8000
just web    # Next.js  → http://localhost:3000
```

Open <http://localhost:3000>.

<details>
<summary>Manual commands without <code>just</code></summary>

```bash
# API
cd apps/api
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn kflow_api.main:app --reload --timeout-graceful-shutdown 3

# Dashboard (second terminal)
cd apps/dashboard
bun install
bun run dev
```

`--timeout-graceful-shutdown 3` keeps `--reload` fast while the notification
SSE stream is open.

</details>

## First run: claim the workspace Owner

No admin credentials live in env. On a fresh database the API prints a one-time
claim URL to its log:

```text
http://localhost:3000/setup-owner?token=...
```

Open the link, choose your name, email, and password, and that account becomes
the workspace **Owner** (Rancher-style).

- The token is stored in the DB, so restarting against the same database
  reprints the same URL.
- Once an Owner exists, the pending token is removed and the notice never
  appears again.
- `KFLOW_BOOTSTRAP_TOKEN` can pin a fixed token for automated setups.
- To start over: stop the API and run `just db-reset` (deletes the local
  `data/kflow.db`). **This wipes all local data.**

In development mode the API also seeds sample demand topics so the radar is
populated before live WhatsApp asks arrive.

## Environment variables

Copy `.env.example` to `.env` at the **repository root**. FastAPI loads that
file regardless of the working directory. Most defaults work for a local demo.

- `KIPPS_TOOL_KEY` — optional; seeds the first hashed API key on boot when no
  key exists yet. After that, manage keys in Settings → Integrations. You can
  also create a key in the dashboard.
- `KIPPS_API_TOKEN` — optional; enables the best-effort Kipps contacts/tags
  mirror (verified contacts API). Empty disables mirroring; local writes still
  succeed.
- `KIPPS_AGENT_UUID` and `KIPPS_WHATSAPP_NUMBER` — required with the token for
  the demand course launch template. Set `KFLOW_API_PUBLIC_URL` to the public
  HTTPS address of the API so Kipps can fetch the uploaded course banner.
- `KFLOW_BREVO_API_KEY` — optional fallback email key; Settings → Email key
  takes precedence. Unset = console sender (logs only).
- **Razorpay test keys are not env vars** — set them in Dashboard → Settings →
  Payments. Only `rzp_test_…` keys are accepted.
- Dashboard overrides go in `apps/dashboard/.env.local` if needed
  (`KFLOW_API_URL`, `KFLOW_SESSION_COOKIE_NAME`); defaults match the local dev
  servers.

Full variable table with defaults: [`development.md#environment-variables`](./development.md#environment-variables)
and [`.env.example`](../.env.example).

## Docker Compose

```bash
# from the repository root
docker compose -f infra/docker-compose.yml up --build
```

- Dashboard: <http://localhost:3000>
- API docs: <http://localhost:8000/api/docs>
- Tools docs: <http://localhost:8000/api/tools/docs>
- Health: <http://localhost:8000/health>

First boot on a fresh volume prints the Owner claim link in the API logs:

```bash
docker compose -f infra/docker-compose.yml logs -f api
```

The SQLite database lives in the named volume `kflow-data` at `/app/data`.
Optional credentials (`KIPPS_API_TOKEN`, `KIPPS_TOOL_KEY`,
`KFLOW_BREVO_API_KEY`, …) can be exported in your shell or placed in
`infra/.env`.

```bash
just docker-up       # build + start
just docker-logs     # follow api + dashboard logs
just docker-down     # stop, keep data
just docker-reset    # stop + wipe the database volume
```

See [`../infra/README.md`](../infra/README.md) for Compose troubleshooting and
production notes.

## Live integration testing (local)

The dashboard works without Kipps or Razorpay credentials. To exercise live
paths from a local run:

### Kipps tools

1. Start the stack and create an API key in **Settings → Integrations** (or set
   `KIPPS_TOOL_KEY` before first boot and copy the seeded key from Settings).
2. Expose the API with a tunnel (e.g. `cloudflared`) so Kipps can reach it.
3. Set `KFLOW_API_PUBLIC_URL` to the public tunnel URL and configure Kipps to
   call `POST <public-url>/api/tools/...` with
   `Authorization: Bearer <kflow_live_...>`.
4. Use `POST /api/tools/ping` first to verify reachability/auth and inspect
   headers. Scripts and reports live in [`../scripts/`](../scripts/) and
   [`../scripts/live-tool-tests/README.md`](../scripts/live-tool-tests/README.md).

### Razorpay test webhook

1. Put `rzp_test_…` key id + secret in **Settings → Payments**.
2. Add the webhook URL shown in Settings → Payments in the Razorpay dashboard
   (test mode) with the events listed in [`payments.md`](./payments.md).
3. For a local run, point `KFLOW_API_PUBLIC_URL` at your tunnel URL so the
   webhook can reach `/api/payments/webhook`.

### Kipps contacts mirror

Run the contacts sync/smoke scripts from the repo root using the API virtualenv:

```bash
apps/api/.venv/bin/python scripts/kipps_contacts_sync.py --pull-only
apps/api/.venv/bin/python scripts/kipps_contacts_sync.py
apps/api/.venv/bin/python scripts/kipps_contacts_smoke.py --help
```

## Tests

```bash
just api-test        # FastAPI pytest suite
just email-test      # packages/email tests
just ci              # api-test + email-test + web-check + web-build
```

Extra Python package suites (from `apps/api` with `.venv/bin/python -m pytest`):
`../../packages/core/tests`, `../../packages/kipps-client/tests`,
`../../packages/payments/tests`.

Dashboard: `bunx tsc --noEmit` and `bun run build` run in CI; UI tests are not
set up yet. Details in [`development.md`](./development.md#testing-strategy).

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Dashboard keeps redirecting to `/login` | Is the API running/healthy? `curl http://localhost:8000/health`; check `KFLOW_API_URL` |
| No owner claim link in logs | A database with an existing Owner was reused; run `just db-reset` for a fresh local workspace |
| Port 3000/8000 already in use | Stop the conflicting process or change the dev port / Compose published port |
| Reset/setup links point at the wrong host | Set `KFLOW_PUBLIC_URL` to the URL your browser uses |
| Razorpay webhook URL shows localhost | Set `KFLOW_API_PUBLIC_URL` to a public tunnel URL and restart the API |
| Dashboard build fails on Node version | Use Node 20+ and Bun 1.2.10 (`bun --version`) |
| Docker build fails pulling base images | Check network/Docker Hub access; `docker compose -f infra/docker-compose.yml config` validates the file |
