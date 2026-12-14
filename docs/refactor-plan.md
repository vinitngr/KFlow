# Decoupling and refactor plan

## Goals

1. Kipps-specific code is isolated and replaceable.
2. Business rules live once, in `packages/core`, and are used by the API.
3. The API has one persistence boundary (`packages/db`).
4. The dashboard is UI only and talks to the API over HTTP.
5. Large dashboard files are split by responsibility.
6. The existing demo keeps working after every step.

## Non-goals

- Multi-tenancy.
- Rewriting the UI.
- Adding a database before the contracts are stable.
- Changing visual design.

## Target boundaries

```
apps/dashboard          Next.js UI only (no rules, no Kipps)
apps/api/routes         thin FastAPI routers
apps/api/routes/tools   one file per business action
apps/api/routes/admin   dashboard/admin endpoints
apps/api/jobs           reminders, nudges, sweeper, polling
apps/api/plugins        auth (shared key/HMAC), logging, errors
packages/core           pure rules and state transitions
packages/db             persistence adapter (memory now, DB later)
packages/kipps-client   everything Kipps
packages/shared         wire schemas/types for dashboard + api
```

## Phases

### Phase 0 — documentation (done)

- AGENTS guide, architecture, domain, Kipps contracts, discovery log.
- No endpoint is treated as verified until recorded.

### Phase 1 — monorepo shell (done)

- Move the Next.js app to `apps/dashboard`.
- Keep root `README.md`, `AGENTS.md`, `docs/`, `.env.example`, `.gitignore`.
- Add `apps/api`, `packages/*`, `kipps-config/`, `scripts/`, `docs/diagrams/`
  with `.gitkeep` placeholders.
- Update trees and commands in the docs.

### Phase 2 — API scaffold

- Create the FastAPI app under `apps/api` (entrypoint and dependency file TBD).
- Add `plugins/`: auth, logging, errors, request id.
- Add `routes/admin/`: a health endpoint and the first dashboard read endpoint.
- Add `routes/tools/`: manifest + execute wiring, initially returning
  `CONFIG_ERROR`/not-implemented for tools that need Kipps.
- Add the test layout and runner (TBD).
- Nothing in the dashboard calls it yet.

### Phase 3 — core extraction

- Move refund policy, routing score, demand dedupe, and conversation
  transitions from `apps/dashboard/hooks/use-kflow.tsx` / `lib/routing.ts` into
  `packages/core`.
- Keep pure functions. Add boundary tests.
- The dashboard stops owning these rules; temporary duplication is allowed
  only until the API endpoints exist, and must be tracked.

### Phase 4 — persistence

- Define the persistence interface and a memory adapter in `packages/db`.
- Seed from the existing demo data.
- Choose the real DB layer (Python-compatible) before production.
- API routes read/write through the adapter, not raw queries.

### Phase 5 — tool API

- Implement each tool in `apps/api/routes/tools/<tool_name>.py`.
- Register them in the manifest.
- Implement `POST /api/kipps/tools` and `GET /api/kipps/tools`.
- Implement `POST /api/kipps/events` with auth + idempotency.
- Tests for auth, validation, envelopes, refund policy, idempotency.

#### Outbound gate

- Do **not** invent Kipps endpoints or payloads.
- Start with a narrow internal interface (`send_text`, `send_template`, …) in
  `packages/kipps-client` and a fake transport.
- Implement the real adapter only after the contract is recorded as `verified`
  in `docs/kipps/discovery-log.md`.
- Tests use the fake transport, not guessed Kipps JSON.

### Phase 6 — dashboard wiring

- Replace the mock provider reads/writes with admin API calls, screen by screen.
- Keep the mock as a fallback for demo mode behind a flag.
- The dashboard must not gain business rules while doing this.

### Phase 7 — split large dashboard files

Only after the above is stable.

#### `apps/dashboard/lib/mock-data.ts` (~660 lines) → `lib/demo/`

- `constants.ts` — tag colors, status columns, steps, chart series
- `random.ts` — seeded RNG, learners, funnel
- `chat-templates.ts` — `CTPL`, `RQUEUE`
- `seed-team.ts`
- `seed-chats.ts`
- `seed-refunds.ts`
- `seed-courses.ts`
- `seed-groups.ts`
- `seed-log.ts`
- `seed-rules.ts`
- `seed-settings.ts`
- `index.ts` — `Data`, `createEmptyData`, `createInitialData`
- Keep `lib/mock-data.ts` as a tiny re-export barrel so existing imports keep
  working.

#### `apps/dashboard/hooks/use-kflow.tsx` (~1,170 lines) → `hooks/kflow/`

- `types.ts` — context type, toast type
- `use-core.ts` — data state, commit, toast, selectors, modal/form, routing
- `use-conversations.ts` — grab, escalate, reply, resolve, call, simulate
- `use-refunds.ts` — claim, checklist, move, reject, simulate
- `use-growth.ts` — demand status, course create/publish, nudge
- `use-team.ts` — member CRUD, skills toggle, form
- `use-settings.ts` — SLA rules, settings
- `use-audience.ts` — groups, members, broadcast, course files
- `provider.tsx` — compose hooks, run background timer
- `hooks/use-kflow.tsx` — re-export `useKFlow`, `KFlowProvider`
- Move the background timer into its own hook to keep the provider small.

#### `apps/dashboard/components/views/settings-view.tsx` (~310 lines)

- One component per tab under `components/views/settings/`:
  `general-tab.tsx`, `email-tab.tsx`, `voice-tab.tsx`, `escalation-tab.tsx`,
  `refund-policy-tab.tsx`, `integrations-tab.tsx`, `settings-view.tsx` shell.

#### `apps/dashboard/components/modals/course-modal.tsx` (~400 lines)

- Extract the form sections and file list into `components/modals/course/`.

## Acceptance criteria

- `bun run lint` and `bun run build` pass in `apps/dashboard` after each phase.
- API lint/type/test command (TBD) passes after each API phase.
- No file over 400 lines.
- No Kipps call outside `packages/kipps-client`.
- No business rules in FastAPI route handlers or React components.
- Demo UI behaves exactly as before.
- Every tool is documented, validated, and tested.
- No tenant fields anywhere.

## Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| UI regressions while splitting hooks | Move code verbatim first, then type; run build after each slice |
| Two sources of truth | Introduce `packages/db` before wiring tools; document the gap |
| Dashboard and API drift | Shared contracts in `packages/shared`; one HTTP contract |
| Inventing Kipps' API | Hard rule in AGENTS.md; outbound stays TBD until discovery log says `verified` |
| Secrets leaking to client | API-only env, no `NEXT_PUBLIC_` Kipps vars, lint/review |
| Duplicate side effects on retry | Idempotency keys and unique refund-per-order checks |
| Node/Python tooling mismatch (`Prisma`, `Zod`) | Decide Python-compatible DB and schema strategy before Phase 4 |
