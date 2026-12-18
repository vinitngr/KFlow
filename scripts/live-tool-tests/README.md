# KFlow live tool tests

This folder is an isolated, real-HTTP integration suite for the tool routes
currently registered in `apps/api/src/kflow_api/routes/tools/`. It does not use
FastAPI's test client or mocks. It uses the local `curl` executable for requests
and writes a concise `report.md`.

## Setup

Use a non-production environment whenever possible. Credentials are read only
from environment variables and are never printed or written to the report.
Do not paste tokens into source files or command arguments.

```bash
export KFLOW_TEST_BASE_URL="https://<your-api-host>"
export KFLOW_TOOL_API_KEY="<tool-api-key>"
# Alternative for X-API-Key or a different auth header name/value:
# export KFLOW_TOOL_AUTH_HEADER_NAME="X-API-Key"
# export KFLOW_TOOL_AUTH_HEADER_VALUE="<tool-api-key>"
# Optional; needed to enumerate every live course and for attribute checks.
export KFLOW_ADMIN_COOKIE="kflow_session=<admin-session-cookie>"
# Optional; otherwise the runner can only discover the first five search results.
export KFLOW_TEST_COURSE_IDS="course-id-1,course-id-2"
export KFLOW_TEST_PHONE="+<country-code><test-number>"
export KFLOW_TEST_NAME="KFlow Integration Test"
export KFLOW_TEST_EMAIL="integration-test@example.invalid"
export KFLOW_TEST_COURSE_ID="<dedicated-test-course-id>"
# Optional; check status for a specific order without changing it.
export KFLOW_TEST_ORDER_ID="ORD-xxxxxxxx"
# Optional override; otherwise the runner selects an enrolling batch from get_course.
export KFLOW_TEST_BATCH_ID="<test-batch-id>"

python3 scripts/live-tool-tests/run_live_tests.py
```

For isolated runs, use one command per tool group; each writes its own report:

```bash
python3 scripts/live-tool-tests/run_ping.py
python3 scripts/live-tool-tests/run_courses.py
python3 scripts/live-tool-tests/run_demand.py --include-write-tools
python3 scripts/live-tool-tests/run_refunds.py --include-write-tools
python3 scripts/live-tool-tests/run_payments.py --include-payment-writes
```

Reports are `report-ping.md`, `report-courses.md`, `report-demand.md`,
`report-refunds.md`, and `report-payments.md`. The aggregate runner remains
available as `run_live_tests.py`.

`KFLOW_TOOL_AUTHORIZATION` can supply a complete `Authorization` value such as
`Bearer <key>`. Use `KFLOW_TOOL_AUTH_HEADER_NAME` and
`KFLOW_TOOL_AUTH_HEADER_VALUE` for another header, such as `X-API-Key`.
`KFLOW_ADMIN_COOKIE` is a separate dashboard session cookie; the tools API key
cannot update course attributes.

The runner verifies `/api/tools/ping` before starting other checks. If ping
fails, it stops before read/write tests and reports whether the response looks
like a Cloudflare edge block or an API-level key rejection. This prevents a
blocked endpoint from producing a long list of duplicate failures or reaching
opt-in writes.

## Coverage

Read-only default:

- `ping`, broad course search, no-match search, and search filters for every
  discovered mode.
- Course input validation (missing/unknown IDs and invalid sections), plus
  missing-key and invalid-key rejection.
- `get_course` for overview, batches, syllabus, demo, and all sections, checking
  current course attributes, batch/module data where available, and URL/Meet
  link leakage.
- Payment and refund status lookups when a dedicated test phone is supplied.
- With `KFLOW_ADMIN_COOKIE`, all live courses are enumerated. Without it, search
  exposes at most five courses, so exhaustive course coverage is not possible.

Opt-in writes:

- `--include-write-tools` creates a uniquely named waitlist entry and refund
  request. These records persist; use a test phone and disposable environment.
- `--include-payment-writes` exercises enrollment, order creation, status
  lookup, and payment-link regeneration independently of waitlist/refund tests.
  This may call the configured payment provider and create persistent records.
  Set a dedicated test course, phone, and email first; the runner selects an
  enrolling batch from `get_course` unless `KFLOW_TEST_BATCH_ID` is set.
- `--update-test-course` temporarily changes title, mode, category, level, and
  price for the explicitly configured test course, checks both tool lookups,
  and restores the original values. It requires the admin session cookie and
  a **dedicated disposable course**. Do not point it at a learner-facing course.

Examples:

```bash
python3 scripts/live-tool-tests/run_live_tests.py --include-write-tools
python3 scripts/live-tool-tests/run_live_tests.py --include-payment-writes
python3 scripts/live-tool-tests/run_live_tests.py --update-test-course
```

The runner does not call planned-but-unregistered tools such as
`get_learner_status`, `report_internal_issue`, or `request_team_help`. It tests
the current router implementation, not stale or planned catalog entries.

## Report

Failures appear as short bullets under **Issues** in `report.md`. Skips explain
which optional access/configuration is needed. A failing write test may leave
the created test record in place; inspect it in the admin UI before retrying.
