# KFlow documentation

Start with the root [`README.md`](../README.md) for the product overview and
quick start. This folder has two audiences — keep the tracks separate.

## Getting started

- [`setup.md`](./setup.md) — local + Docker setup, first-run owner claim, env
  overview, live integration checks, tests, troubleshooting.
- [`development.md`](./development.md) — contributor guide: commands, full env
  reference, auth internals, conventions, how to add tools/Kipps calls, testing.

## Visuals

- [`diagrams/`](./diagrams/) — Mermaid diagrams for system context,
  architecture, tool calls, payments, data model, auth, demand/tags, and
  deployment. Includes the workflow for adding exported **Excalidraw**
  diagrams under [`diagrams/excalidraw/`](./diagrams/excalidraw/README.md),
  plus the [live Excalidraw board](https://excalidraw.com/#json=rpoRsICPfhBDTNddSODY8,RoHX_h0a7eFgPFAWwQiFww).
- [`assets/`](./assets/README.md) — README media map: banner, architecture
  export, tool mind map, redacted product screenshots, and naming/redaction
  rules.
- [`../infra/README.md`](../infra/README.md) — Dockerfiles and Compose stack
  (dashboard + API + SQLite volume).

## For the KFlow team (us)

- [`architecture.md`](./architecture.md) — system context, monorepo layers,
  dependency rules, target folder structure, file-size policy.
- [`diagrams/`](./diagrams/) — architecture and flow diagrams (Mermaid +
  Excalidraw drop-in folder).
- [`tools-catalog.md`](./tools-catalog.md) — living catalog of every
  Kipps-callable tool (inputs, access policy, status).
- [`tool-contracts.md`](./tool-contracts.md) — index of every Kipps-callable
  tool and where its contract lives.
- [`courses-api.md`](./courses-api.md) — Course Admin API contracts
  (courses, batches, schedules, Meet attendance, demo joiners, `/docs`).
- [`broadcast-api.md`](./broadcast-api.md) — draft bulk-broadcast audience
  payload (tag pools, union/intersect, ignore list); sending blocked on Kipps.
- [`payments.md`](./payments.md) — orders, Razorpay test mode, webhook flow,
  payment/enrollment policy semantics.
- [`activity.md`](./activity.md) — internal activity feed, event taxonomy,
  compression, and producers.
- [`kipps-setup.md`](./kipps-setup.md) — configuring the Kipps side (prompt,
  function JSON, templates, KB).
- [`development.md`](./development.md) — local setup, dashboard and FastAPI
  commands, env vars, conventions, how to add a tool or a Kipps call, testing.
- [`domain/edtech.md`](./domain/edtech.md) — the business domain: learners,
  orders, courses, refunds, demand, routing, escalation, policies.
- [`domain/tags.md`](./domain/tags.md) — tag management: local source of truth,
  assignment rules, enrollment auto-tags, Kipps tag mirror/sync.
- [`refactor-plan.md`](./refactor-plan.md) — how to decouple the demo UI, move
  logic into the FastAPI API, and split oversized files.
- [`examples/payload-models.md`](./examples/payload-models.md) — build request
  and response bodies from imported models instead of inline JSON dicts.
- [`TODO.md`](./TODO.md) — current state, remaining work, and blocked items.

## For the Kipps integration (both teams)

- [`kipps/README.md`](./kipps/README.md) — who owns what, the two directions of
  traffic, endpoint map, environment variables.
- [`kipps/authentication.md`](./kipps/authentication.md) — inbound API-key
  verification and outbound token usage (TBD).
- [`kipps/tools-api.md`](./kipps/tools-api.md) — the tool API Kipps calls on
  KFlow (request/response contracts and tool catalog).
- [`kipps/sending-messages.md`](./kipps/sending-messages.md) — our send flow and
  internal endpoint; Kipps template send verified, text/media **TBD**.
- [`kipps/client-api.md`](./kipps/client-api.md) — outbound Kipps integration;
  contacts live-verified, send-template contract verified and implemented in
  the client; text/media/conversations/events **TBD**.
- [`kipps/contacts-api.md`](./kipps/contacts-api.md) — verified Kipps contacts,
  tags, assignees, custom-fields API and SDK surface.
- [`kipps/events-api.md`](./kipps/events-api.md) — our inbound event receiver;
  Kipps payloads **TBD**.
- [`kipps/discovery-log.md`](./kipps/discovery-log.md) — the single place to
  record newly discovered Kipps endpoints, fields, and behaviour.
- [`../kipps-config/BUGS.md`](../kipps-config/BUGS.md) — Kipps API findings and
  mismatches observed during live integration.

## Documentation rules

1. Separate **verified** facts from **assumed** contracts. Mark assumptions.
2. One topic per file. Sending messages does not belong in the tool API doc.
3. Every endpoint doc includes: purpose, auth, request, success response,
   error responses, and at least one example.
4. When behaviour is discovered, update `kipps/discovery-log.md` first, then
   the affected contract doc.
5. Link instead of duplicating. If two docs need the same example, keep it in
   the most specific doc and link to it.
6. Remove or correct stale docs in the same change that changes behaviour.
7. Prefer Mermaid for technical diagrams (renders on GitHub, diffable); put
   polished Excalidraw exports under `diagrams/excalidraw/` with their
   `.excalidraw` source when possible.
