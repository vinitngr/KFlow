# Activity and audit feed

`GET /api/admin/activity` is an admin-only, newest-first workspace feed. It accepts `category`, `type`, `actorId`, `subjectType`, `subjectId`, `q`, `since`, `until`, `limit` (1–200, default 50), and `offset`. The response has `events`, `total`, `limit`, and `offset`. Each event has a stable `type`, `category`, `severity`, `summary`, an actor snapshot, subject reference, open `meta`, `count`, `firstAt`, and `lastAt`.

Every producer calls `record_activity` in `services/activity.py` inside its business transaction. It never directly inserts an `ActivityEvent`. A rollback removes both the business change and its event. The exception is an authenticated tool failure, which is recorded in a separate transaction after the failed request. Actor snapshots survive deletion of the team member. `team` means an internal member, `api_key` a verified KFlow API key (its configured name and internal ID), `kipps` a legacy AI actor, and `system` a job or webhook; learner contacts are subjects or metadata, never team actors. API-key tokens and hashes are never activity data.

Metadata is event-specific, JSON compatible, and intentionally open for future event families. Producers must allowlist safe fields. Passwords, keys, provider payloads, payment URLs, and complete customer messages do not belong in the feed. The central writer also redacts common secret field names. Settings events store changed **section names only**, never their values. A course update stores changed fields and before/after values for ordinary course data. Payment and enrollment events store internal contact IDs, amount, and currency, not customer details or provider payloads. The admin feed resolves contact IDs to the current contact name and phone when available, replacing the raw ID in the response; if the contact no longer exists, the ID remains as a fallback.

Settings → Activity saves category preferences for future activity filtering. The
current activity writer still records every category, including security and
settings events. Escalation email delivery failures are recorded separately
without provider payloads or credentials.

Repeated `settings.updated`, `team.member_updated`, `course.updated`, `batch.updated`, `demand.updated`, and `tool.failed` events by the same actor and subject within ten minutes are grouped. `count` increases and `lastAt` advances. The first timestamp remains available in `firstAt`; change maps preserve the earliest `from` and latest `to` values. Create, delete, payment, and login/logout events stay separate. No-op updates produce no event where the producer can detect them.

| Domain | Implemented events | Planned events |
| --- | --- | --- |
| Auth and team | login, logout, member invite/update/remove | password changes and invite resend/activation detail |
| Settings | workspace sections, logo, API key create/revoke | — |
| Courses | create/update/publish/delete, batch create/update/holidays, banner changes | demo joiner lifecycle |
| Commerce | enrollment create/drop/batch assignment, order create/cancel/expiry, payment paid | — |
| Refunds | request received; claim, release, verify, approve, decline, settle, review | — |
| Demand | new topic | topic edit/delete |
| Tools | authenticated tool failures (KFlow errors after key verification) | internal issue tool execution |
| Operations | escalation created and picked up | request intake, broadcasts and recipient delivery |

The event catalog may reserve type names in `EVENT_SPECS`, but a catalog entry alone does not mean its producer is implemented. Add a row above, a safe metadata contract, and an event emission at the service that owns the state transition when each feature lands. Kipps outbound API shapes remain TBD.
