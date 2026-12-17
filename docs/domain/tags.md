# Tag management

How KFlow groups contacts with tags, how tags are assigned/removed, and how
they mirror to Kipps. This is the source of truth for agents working on tags.

## Core decision

**KFlow's database is the source of truth for tags and assignments.** Kipps is
a best-effort mirror so Kipps inbox/campaigns can group the same contacts.

Why:

- Kipps' contact PATCH replaces the **whole** `tags` array — a blind write can
  wipe tags added in Kipps.
- KFlow needs tags when Kipps is down or unconfigured.
- We need to know *why* a tag exists (which enrollment/refund/wishlist record
  created it).

Business records still own the facts:

| Fact | Owner |
| --- | --- |
| Learner is enrolled in a course | `enrollments` |
| Refund was requested | future `refund_requests` |
| Learner wants a course | `demand_entries` (demand radar / waitlist) |
| Contact belongs to a group | `tags` + `contact_tags` |

A tag never owns business state. Deleting/removing a tag assignment never
deletes the underlying business record.

## Do tags go to Kipps AI?

No business rule may depend on Kipps-side tags. Kipps tags are contact metadata
for grouping/filtering in Kipps (inbox/campaigns/human team); whether Kipps' AI
sees them is a Kipps-side configuration choice. KFlow reads its own tables.

Mirroring to Kipps is behind config (`KIPPS_CONTACT_SYNC_ENABLED`) and is
failure-tolerant: local writes succeed even when Kipps fails.

## Tag types

`tags.type` is a closed set in application code (stored as a short string):

| Type | Meaning | Status |
| --- | --- | --- |
| `manual` | Admin-added label | Active: admin UI creates/assigns/deletes |
| `enrollment` | Derived from an enrollment (fundamental `Enrolled` + course + batch tags) | Active auto-tag |
| `refund` | Derived from a refund request | Reserve type; add when refund domain exists |
| `wishlist` | Derived from a demand/waitlist entry | Active — demand radar auto-tag |
| `waitlist` | Derived from a waitlist entry | Reserve type; demand uses `wishlist` |
| `campaign` | Campaign audience tag | Reserve type; add when campaigns exist |
| `system` | System rule (e.g. inactive) | Reserve type; add when rules exist |
| `kipps` | Tag imported from Kipps that KFlow did not create | Active — imported by pull |

**Current implementation scope:** `enrollment` and demand-radar `wishlist`
auto-tagging. Do not seed or emit tags for refund/campaign/etc. until those
domains are built. When each domain is added, define its tag slug/rule here
first.

## Data model

### `tags`

One row per tag definition.

| Column | Notes |
| --- | --- |
| `id` | UUID string, primary key |
| `org_id` | FK `organizations.id`, default `1` (single-org rule) |
| `name` | Display name, e.g. `Enrolled: Golang` |
| `slug` | Stable key, lowercase kebab-case, unique per org |
| `type` | One of the tag types above |
| `kipps_tag_id` | Nullable string (UUID from Kipps); Kipps tag id once mirrored/imported |
| `created_at`, `updated_at` | Timestamps |

- Kipps tag `name` is the local `slug` (matches Kipps examples like
  `kubernetes-waitlist`). `name` is for KFlow display only.
- `slug` is immutable after creation. Renames change `name` only.
- Unique constraint: `(org_id, slug)`.

### `contact_tags`

One row per assignment; a contact can have many tags from many sources.

| Column | Notes |
| --- | --- |
| `id` | UUID string, primary key |
| `org_id` | FK `organizations.id`, default `1` |
| `contact_id` | FK `contacts.id` ON DELETE CASCADE |
| `tag_id` | FK `tags.id` ON DELETE CASCADE |
| `source_type` | `manual`, `enrollment`, … |
| `source_id` | Source record id; use `""` for manual |
| `created_at` | Timestamp |

- Unique constraint: `(contact_id, tag_id, source_type, source_id)`.
- `source_type` + `source_id` is polymorphic: no DB foreign key to source
  tables. Enforce integrity in the service layer.
- **Never remove all tags of a type from a contact.** Remove by
  `source_type + source_id` so one cancelled enrollment does not remove
  another enrollment's tag.

### Contact identity

- Contacts are unique by **normalized phone**: digits only, with `+91` added
  for bare 10-digit or leading-0 11-digit Indian numbers (`+91 9000000001`,
  `+919000000001`, `919000000001` and `09000000001` are one contact).
- New writes store the canonical `+<digits>` phone. Boot-time
  `repair_contacts` canonicalizes old rows, merges duplicate phones (keeping
  the Kipps-linked/richest row and moving orders, enrollments, tags, and
  demand entries), and replaces phone-only names with readable `Lead {last4}`
  placeholders. Pull-sync can later fill a real name from Kipps.

### `contacts` additions

- `kipps_contact_id` (nullable string UUID) — Kipps contact id, unique when present.
- `kipps_synced_at` (nullable datetime).

## Enrollment auto-tag rule (current scope)

Every enrollment contributes up to three tags, all with `type="enrollment"`
and all keyed to the enrollment row (`source_type="enrollment"`,
`source_id=enrollment.id`):

1. **Fundamental enrolled tag** — `slug="enrolled"`, `name="Enrolled"` — while
   the contact has any active enrollment.
2. **Course tag** — `slug="enrolled-{course_id}"` lowercased,
   `name="Enrolled: {course.title}"`.
3. **Batch tag** (when `batch_id` is set) —
   `slug="batch-{batch_id}"` lowercased,
   `name="Batch: {course.title} — {batch.name}"`.

Rules:

- When an enrollment is created or becomes active (`active`, `stalled`,
  `completed`), `on_enrollment_changed` upserts those assignments.
- Moving the learner to another batch replaces that enrollment's batch
  assignment; clearing the batch removes it while keeping course + enrolled.
- Dropping/cancelling removes that enrollment's assignments only. Because one
  assignment row exists per enrollment and tag, the contact keeps the
  `Enrolled`/course/batch tag while any other active enrollment still
  contributes it, and loses it automatically when none do.
- Re-enrolling the dropped enrollment row recreates its assignments.
- Course/batch renames update the local tag display name (slug is stable).
- Boot-time `backfill_enrollment_tags` reconciles existing enrollments.
- All enrollment, drop, payment-webhook, paid, and batch-assignment paths push
  the contact's tags to Kipps after the local commit.

## Demand / waitlist auto-tag rule

- Create one tag per demand topic (`demand_topics.id`):
  - `slug = "demand-{demand_id}"` lowercased, e.g. `demand-30333b6f-...`
  - `name = "Demand: {topic.topic}"`
  - `type = "wishlist"`
- When a waitlist/demand entry with a contact is recorded, upsert the
  assignment with `source_type="wishlist"`, `source_id=entry.id`.
- Renaming the topic updates the tag `name`; the slug stays stable.
- Deleting a demand topic removes its tag locally and best-effort in Kipps.
- `record_demand` pushes the contact's tags best-effort after the local commit;
  `backfill_demand_tags` is idempotent and runs at boot for existing entries.

## Service API

All tag reads/writes go through named service functions in `apps/api` (no SQL
in routes/components). Local core functions flush; commit-only `create_tag` /
`delete_tag` commit locally, and the `tag_sync` wrappers add the Kipps mirror.

Local service (`services/tags.py`):

```python
list_tags(db) -> list[Tag]
tag_or_404(db, tag_id) -> Tag
create_tag(db, *, slug, name, type="manual") -> Tag
delete_tag(db, tag) -> None
ensure_tag(db, *, slug, name, type) -> Tag
assign_tag(db, *, contact_id, tag_id, source_type, source_id) -> ContactTag
remove_assignment(db, *, source_type, source_id) -> int
remove_contact_tag(db, *, contact_id, tag_id, source_type="manual", source_id="") -> bool
contact_tags_for(db, contact_id) -> list[Tag]
tags_for_contact_sync(db, contact_id) -> list[Tag]  # includes kipps_tag_id
on_enrollment_changed(db, enrollment) -> None
backfill_enrollment_tags(db) -> int
```

Kipps mirror (`services/tag_sync.py`, `services/contact_sync.py`):

```python
tag_sync.create_tag(db, config, *, slug, name, type="manual", client=None) -> Tag
tag_sync.delete_tag(db, config, *, tag_id, client=None) -> bool
tag_sync.assign_contact_tag(db, config, *, contact_id, tag_id, source_type="manual", source_id="", client=None) -> ContactTag
tag_sync.remove_contact_tag(db, config, *, contact_id, tag_id, source_type="manual", source_id="", client=None) -> bool
tag_sync.push_contact_tags(db, config, contact_id, *, client=None) -> bool
contact_sync.pull_contacts(db, config, *, client=None) -> PullResult
contact_sync.reconcile(db, config, *, client=None) -> SyncSummary
```

Enrollment/payment/course flows call `push_contact_tags` after the local
transaction commits, wrapped so failures are logged and never fail the local
action. When a course is deleted, its contacts are pushed first while the
course tag is still mapped (so the contact PATCH strips it from Kipps), then
the orphaned `enrolled-{course_id}` tag is deleted locally and in Kipps.
Dropping/cancelling an enrollment removes only that enrollment's assignment
and pushes the contact; the course tag stays for other/future learners.
Deleting a manual tag removes it from every contact locally and deletes the
same Kipps tag. `reconcile` pulls Kipps into KFlow, then pushes every local
contact and all local tags (creating missing Kipps contacts/tags). The CLI
wrapper is `scripts/kipps_contacts_sync.py` (`--pull-only` skips the push
phase).

## Kipps sync rules

### Pull (Kipps → KFlow)

- Paginate `GET /api/v1/contacts/contacts/`; upsert local contact by normalized
  phone; store `kipps_contact_id`, `kipps_synced_at`.
- Only fill missing/placeholder local fields; never overwrite a real local
  name/email blindly.
- Only **unknown** Kipps tags are imported locally as `type="kipps"` with
  `kipps_tag_id` set and assigned with `source_type="kipps"`,
  `source_id=<kipps tag id>`. Tags KFlow already owns (manual, enrollment,
  wishlist, …) are never given Kipps-owned assignments: their membership comes
  from the local source record, and stale `kipps` rows for them are removed on
  pull/boot.
- Pull is on-demand (`contact_sync.pull_contacts` / `scripts/kipps_contacts_sync.py`)
  for now; no background worker.

### Push (KFlow → Kipps)

1. Ensure contact exists in Kipps: get by phone first; treat a response with
   `id: null` (unknown phone, HTTP 200) as missing, then create with
   `source="MANUAL"`. Save returned id in `contacts.kipps_contact_id` and stamp
   `kipps_synced_at`.
2. Ensure every local tag has a Kipps tag:
   - use `tags.kipps_tag_id` (UUID string) when present (rename the remote tag
     to the local slug if its name drifted);
   - otherwise match `GET /api/v1/contacts/contacts/tags/` by name == local
     `slug`;
   - otherwise `POST /api/v1/contacts/tags/` with `name=slug`.
   - Save the returned UUID string on the local `tags` row.
3. Fetch current Kipps contact by phone; its `tags` are **names** (strings).
4. Compute the final array of **tag names**:
   - preserve Kipps tag names that are **not** mapped to any local tag;
   - drop Kipps names mapped to local tags that are no longer assigned;
   - add the `slug` of every currently assigned local tag.
5. `PATCH /api/v1/contacts/contacts/{id}/` with the full final `tags` array of
   names (Kipps replaces the array; unknown names silently create tags, so only
   send names ensured/mapped in step 2).
6. Tag create/delete and contact tag assign/remove mirror to Kipps directly:
   local commit first, then best-effort remote call; remote delete uses the
   stored id or matches by slug.
7. Failures: log, leave local state intact; `reconcile` / the sync script can
   retry (tag DELETE is available for cleanup; live changes are in `BUGS.md`).

- Mirroring is a no-op when `kipps_api_token` is empty or
  `kipps_contact_sync_enabled=false`. Token is read from `KIPPS_API_TOKEN`,
  `KIPPS_API_KEY`, or `KIPPS` (server env only).

## Kipps contact API facts

From the user-provided Kipps API reference (2026-12-16):

- Base URL: `https://backend.kipps.ai` (configurable)
- Auth: `Authorization: Api-Key <KIPPS_API_KEY>`
- Credential test: `GET /tenant/credential-test/`
- Contacts: list/search, get by phone, create, PATCH update
- Contact and tag ids are UUID strings; contact PATCH `tags` is a full
  replacement of **tag names** (not ids). Passing an unknown name auto-creates
  a tag. `view-details` returns a sparse contact with tag-name strings. Tag
  `DELETE` exists. See `BUGS.md` for exact doc mismatches.
- Assignees: list; custom fields: list/create

Wire models and client live only in `packages/kipps-client/`.

## Admin API

Dashboard routes (session auth). Reads need any signed-in user; mutations need
admin/owner. Wired in `routes/admin/tags.py` and the dashboard `/admin/tags`
**Tags & contacts** tab, which shows the tag catalog (including derived
enrollment and demand `wishlist` tags) and the contact list with the actions
below plus **Sync with Kipps**.

- `GET /api/admin/tags` — list tags (including enrollment/imported tags).
- `POST /api/admin/tags` — create a `manual` tag (`name`, optional `slug`) and
  mirror it to Kipps.
- `DELETE /api/admin/tags/{tagId}` — delete a manual/imported tag locally and
  in Kipps. Derived tags (`enrollment`, `refund`, `wishlist`, `waitlist`,
  `campaign`, `system`) return 409; change their source record instead.
- `POST /api/admin/contacts/{id}/tags` — assign a `manual` tag to a contact
  (`{tagId}`) and push the contact's tags to Kipps. Non-manual tags return 409.
- `DELETE /api/admin/contacts/{id}/tags/{tagId}` — remove the manual
  assignment and push the contact. If the tag is still held by a source record
  (e.g. an active enrollment), return 409 instead of overriding the source.
- `POST /api/admin/contacts/sync` — run `contact_sync.reconcile`; returns
  `{summary: {pulled, pushed, failed, skipped}}`. A disabled/unconfigured
  mirror returns `skipped: true`; a hard Kipps failure returns a generic 502
  `UPSTREAM_ERROR` without exposing Kipps payloads.
- `ContactOut` now includes `tags`, `kippsContactId`, `kippsSyncedAt`.
- Do not expose Kipps tokens or raw Kipps payloads.

## Agent rules

1. Never call Kipps outside `packages/kipps-client/`.
2. Never put Kipps wire JSON inline in a service/route/test — use the schemas.
3. Never delete all of a contact's tags of one type; use source identity.
4. Removing a tag never deletes the source business record.
5. Don't add auto-tags for domains that do not exist yet; put them in TODO.
6. Local DB writes must not depend on Kipps availability.
7. Keep `docs/kipps/discovery-log.md` updated when Kipps behaviour is confirmed.
