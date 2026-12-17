# packages/kipps-client — the only place that talks to Kipps

> **Status: skeleton.** No Kipps endpoint, request body, response field, or
> error code is verified yet. See [`docs/kipps/client-api.md`](../../docs/kipps/client-api.md)
> and [`docs/kipps/discovery-log.md`](../../docs/kipps/discovery-log.md).
> Nothing here may invent a shape, and `TBD` means **do not guess**.

This package owns every Kipps-owned payload: what we send to Kipps, what Kipps
sends back, and the webhook/event bodies Kipps delivers. Routes, services, jobs,
and components never talk to Kipps directly.

## Layout

```
packages/kipps-client/
└─ schemas/       # Kipps-owned wire models, one module per payload family
```

`schemas/` is flat — no subfolders. Files are added only when a shape is
verified, e.g. `schemas/messages.py` (send text/template/media),
`schemas/events.py` (webhook payloads), `schemas/common.py` (envelope, auth,
errors). Python modules with `snake_case` names and Pydantic models; the client
code (transport, mapping, retries) is added with the first verified endpoint.

## Rules

1. **Verified only.** A shape lands here after `docs/kipps/discovery-log.md`
   marks it `verified` with a source. Update `docs/kipps/client-api.md` first.
2. **One home per shape.** Kipps-owned payloads live here; our inbound tool and
   event contracts live in `apps/api/src/kflow_api/schemas/`. Do not duplicate.
3. **No inline dicts.** Never hand-write a Kipps request/response body inside a
   route, service, job, or test — define the model here and import it.
4. **Map at the boundary.** Internal models stay ours; Kipps field names appear
   only in this package (or in the mapper that converts between the two).
5. **No secrets.** Tokens come from server config, never from a model default
   and never into a log line.

## Not this package

- `kipps-config/` — artifacts the org pastes into Kipps (system prompt, function
  JSON, message templates). Configuration, not wire models.
- `apps/api/src/kflow_api/schemas/` — our inbound contract that Kipps calls.
- `docs/kipps/` — contracts, discovery log, and setup notes.
