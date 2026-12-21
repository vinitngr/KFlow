# KFlow helper commands.
# Run `just` to list everything, `just <recipe>` to run one.

default:
    @just --list

# ---------------------------------------------------------------------------
# API (FastAPI) — apps/api
# ---------------------------------------------------------------------------

# Create the venv and install all API dependencies. Safe to re-run any time.
api-install:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ ! -x apps/api/.venv/bin/python ]; then
        python3 -m venv apps/api/.venv
    fi
    apps/api/.venv/bin/pip install --upgrade pip -q
    apps/api/.venv/bin/pip install -r apps/api/requirements.txt

# Run the API dev server (http://localhost:8000). First boot on a fresh
# database prints a one-time setup URL to claim the workspace Owner — see
# docs/development.md.
api:
    #!/usr/bin/env bash
    set -euo pipefail
    cd apps/api
    if [ ! -x .venv/bin/uvicorn ]; then
        echo "venv not ready — run 'just api-install' once" >&2
        python3 -m venv .venv
        .venv/bin/pip install --upgrade pip -q
        .venv/bin/pip install -r requirements.txt
    fi
    # The notifications SSE stream holds an open connection. Without a graceful
    # shutdown timeout, `--reload` waits for that connection forever (browser
    # EventSource never closes on its own). 3s bounds the restart.
    exec .venv/bin/uvicorn kflow_api.main:app --reload --timeout-graceful-shutdown 3

# Run the API test suite.
api-test:
    #!/usr/bin/env bash
    set -euo pipefail
    cd apps/api
    if [ ! -x .venv/bin/pytest ]; then
        echo "venv not ready — run 'just api-install' once" >&2
        python3 -m venv .venv
        .venv/bin/pip install --upgrade pip -q
        .venv/bin/pip install -r requirements.txt
    fi
    if ! .venv/bin/python -c "import kflow_email" 2>/dev/null; then
        .venv/bin/pip install -r requirements.txt -q
    fi
    exec .venv/bin/pytest

# Run the email package test suite (kflow_email).
email-test:
    #!/usr/bin/env bash
    set -euo pipefail
    cd apps/api
    if [ ! -x .venv/bin/pytest ]; then
        echo "venv not ready — run 'just api-install' once" >&2
        python3 -m venv .venv
        .venv/bin/pip install --upgrade pip -q
        .venv/bin/pip install -r requirements.txt
    fi
    if ! .venv/bin/python -c "import kflow_email" 2>/dev/null; then
        .venv/bin/pip install -r requirements.txt -q
    fi
    exec .venv/bin/pytest ../../packages/email/tests

# Check the API is up.
api-health:
    curl -fsS http://localhost:8000/health

# Wipe the local SQLite database (apps/api/data — gitignored).
db-reset:
    rm -rf apps/api/data

# ---------------------------------------------------------------------------
# Dashboard (Next.js) — apps/dashboard
# ---------------------------------------------------------------------------

# Install dashboard dependencies from bun.lock.
web-install:
    cd apps/dashboard && bun install --frozen-lockfile

# Run the Next.js dev server (http://localhost:3000).
web:
    cd apps/dashboard && bun run dev

# Type-check the dashboard.
web-check:
    cd apps/dashboard && bunx tsc --noEmit

# Production build of the dashboard.
web-build:
    cd apps/dashboard && bun run build

# Everything CI runs, locally.
ci: api-test email-test web-check web-build

# ---------------------------------------------------------------------------
# Docker (infra/) — dashboard :3000, API :8000
# ---------------------------------------------------------------------------

# Build and start the local Docker Compose stack.
docker-up:
    docker compose -f infra/docker-compose.yml up --build

# Stop the stack (keeps the SQLite volume).
docker-down:
    docker compose -f infra/docker-compose.yml down

# Stop the stack and wipe the SQLite volume.
docker-reset:
    docker compose -f infra/docker-compose.yml down -v

# Follow API + dashboard logs.
docker-logs:
    docker compose -f infra/docker-compose.yml logs -f api dashboard
