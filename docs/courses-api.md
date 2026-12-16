# Course Admin API (Target Contract)

> **Status: implemented in `apps/api`, wired to the dashboard.** The routes live
> under `apps/api/src/kflow_api/routes/admin/` and the dashboard calls them
> through `apps/dashboard/lib/course-api.ts`. Fields below match
> `schemas/course_outputs.py`; anything marked **TBD** here has no backend yet
> because it needs the Kipps outbound API (broadcast, nudges) or a confirmed
> Google Meet import contract.

## Interactive API Docs (`/docs`)

FastAPI automatically generates and serves interactive OpenAPI documentation out of the box—no manual UI is needed:

- **Swagger UI:** `GET /docs`
- **ReDoc:** `GET /redoc`
- **OpenAPI JSON:** `GET /openapi.json`

Once a FastAPI router uses Pydantic request/response models (under `apps/api/src/kflow_api/schemas/`), every endpoint, payload field, and example appears in `/docs` automatically. In production, `/docs` can be gated behind `Settings.is_development` if you want it hidden from public traffic.

---

## Authentication & Conventions

- **Auth:** Session cookie (`kflow_session`) verified by `AdminAuthMiddleware`.
- **Field naming:** JSON wire payloads use `camelCase` to match `apps/dashboard/lib/types.ts`.
- **Single-org:** No `tenantId` or `workspaceId` in any path or payload.

---

## Endpoints

### 1. Create Course

`POST /api/admin/courses`

Creates a course with initial batches, weekly schedule, syllabus modules, demo class policy, and asset references.

**Request (`CourseCreatePayload`):**

```json
{
  "title": "Applied AI Workflows for Ops Teams",
  "category": "Tech",
  "mode": "Remote live",
  "level": "Intermediate",
  "language": "English + Hindi",
  "instructor": "Aarav Mehta",
  "description": "Hands-on cohort for operations teams automating support and reporting.",
  "tags": ["Live cohort", "WhatsApp support"],
  "price": 2999,
  "seats": 30,
  "durationWeeks": 6,
  "demandId": "DEM-02",
  "batches": [
    {
      "name": "Evening Cohort",
      "capacity": 30,
      "mentor": "Aarav Mehta",
      "schedule": {
        "startDate": "2026-12-15",
        "endDate": "2027-01-26",
        "days": [1, 3, 5],
        "startTime": "19:30",
        "durationMinutes": 75,
        "timezone": "Asia/Kolkata",
        "meetUrl": "https://meet.google.com/kflow-b1",
        "holidays": []
      }
    }
  ],
  "syllabus": [
    {
      "title": "Foundations & setup",
      "summary": "Core concepts and environment walkthrough.",
      "topics": ["Orientation", "First exercise"],
      "sessions": 2,
      "status": "published"
    }
  ],
  "demo": {
    "enabled": true,
    "maxPerLearner": 1,
    "capacity": 25,
    "meetUrl": "https://meet.google.com/kflow-demo",
    "nextSession": "2026-12-15T18:00"
  },
  "assets": [
    { "name": "Course-syllabus.pdf", "kind": "PDF", "description": "Syllabus handed out on day one" }
  ]
}
```

Query/body flag `publish: boolean` (optional, default `false`) determines whether initial status is `"Live"` or `"Draft"`.

**Response (`201 Created`):** Full `Course` object with generated `id` (e.g. `CRS-05`).

---

### 2. List & Get Course

- `GET /api/admin/courses` — course cards for the catalog. Aggregates
  (`enrolled`, `prog`, `comp`, `stalled`, `modules`) are computed; `learners`
  stays empty so list responses avoid the per-contact join.
- `GET /api/admin/courses/{courseId}` — the full aggregate: metadata,
  `batches[]`, `syllabus[]`, `files[]`, `learners[]` (with `attendance` map by
  `YYYY-MM-DD`), `demo` policy, and `demoJoiners[]`.

Both require a signed-in session; any member may read.

---

### 3. Publish, Settings & Delete Course

- `POST /api/admin/courses/{courseId}/publish` — transitions a `Draft` course to
  `Live`; publishing again is a no-op. The linked `demandId` stays a plain
  reference until the demand module has tables. **Waitlist notification is TBD**
  (needs Kipps outbound).
- `PATCH /api/admin/courses/{courseId}` — partial metadata update: `title`,
  `category`, `mode`, `level`, `language`, `instructor`, `description`, `tags`,
  `price`, `seats`, `durationWeeks`. Omitted fields keep their value; nullable
  fields can be cleared with `null`. Admin only.
- `POST /api/admin/courses/{courseId}/banner` — upload a PNG/JPEG/WebP cover
  image (max 2 MB, multipart field `banner`). Sets `bannerUrl` to the public
  `GET /api/courses/{courseId}/banner`.
- `DELETE /api/admin/courses/{courseId}/banner` — remove the cover image and
  clear `bannerUrl`. Idempotent. Admin only.
- `DELETE /api/admin/courses/{courseId}` — deletes the course, its batches,
  syllabus, files, demo joiners, enrollments and attendance. **Contacts are not
  deleted**: a person may be enrolled elsewhere. Admin only.

---

### 4. Batches, Schedules & Leave Dates

- `POST /api/admin/courses/{courseId}/batches` — Add a new time-slot batch (`CourseBatchInput`).
- `PATCH /api/admin/courses/{courseId}/batches/{batchId}` — Update `name`, `capacity`, `mentor`, `status`, or `schedule` (`startDate`, `endDate`, `days` `[0..6]`, `startTime`, `durationMinutes`, `timezone`, `meetUrl`).
- `POST /api/admin/courses/{courseId}/batches/{batchId}/holidays` — Add a leave date: `{ "date": "2026-12-25", "label": "Christmas" }`.
- `DELETE /api/admin/courses/{courseId}/batches/{batchId}/holidays/{date}` — Remove a leave date.

---

### 5. Learners, Batch Assignment & Meet Attendance

- `POST /api/admin/courses/{courseId}/learners` — enroll a learner by
  `{ name, phone, email?, batchId?, source? }`. The contact is reused when the
  phone already exists; one enrollment per (contact, course).
- `PATCH /api/admin/courses/{courseId}/learners/{learnerId}/batch` — Assign or reassign a learner's cohort: `{ "batchId": "CRS-01-B1" }` (or `null`).
- `POST /api/admin/courses/{courseId}/batches/{batchId}/attendance` — mark one
  learner for one day: `{ learnerId, date, mark: present|absent|excused }`.
  The learner must be assigned to that batch (400 otherwise).
- **Google Meet attendance import — TBD, not implemented.** No endpoint exists;
  the dashboard has no sync button. It waits on a confirmed Meet contract.

---

### 6. Syllabus & Assets

- `POST /api/admin/courses/{courseId}/syllabus` — Append a syllabus module (`SyllabusModuleInput`).
- `DELETE /api/admin/courses/{courseId}/syllabus/{moduleId}` — Remove a module and re-index `order`.
- `POST /api/admin/courses/{courseId}/files` — Register/upload a course asset
  (`{ "name": "...", "kind": "PDF", "description": "what the file is for" }`;
  description is optional but recommended — admins and the agent use it to
  pick the right asset).
- `DELETE /api/admin/courses/{courseId}/files/{fileId}` — Remove an asset.

---

### 7. Bulk Course Broadcast & Nudge (WhatsApp) — TBD

Not implemented. Sending needs the Kipps outbound contract
(`packages/kipps-client/`), which is still unverified, so the learners nudge
button shows a "not connected yet" toast and sends nothing. The misplaced
course-level broadcast and quick-schedule blocks were removed from the course
Assets tab; bulk messaging belongs to Broadcast/Contacts, and schedule edits
belong to Batches & Schedule.

Planned (do not implement from this sketch):
- `POST /api/admin/courses/{courseId}/broadcast`
  - Request: `{ "audience": "all" | "<batchId>", "subject": "...", "message": "..." }`
  - Idempotency key recommended (`Idempotency-Key` header).
- `POST /api/admin/courses/{courseId}/nudge-stalled` — check-in nudge to
  stalled learners.

---

### 8. Demo Class Policy & Joiner Register

- `PATCH /api/admin/courses/{courseId}/demo` — Update `enabled`, `maxPerLearner`, `capacity`, `meetUrl`, `nextSession`.
- `POST /api/admin/courses/{courseId}/demo/joiners` — register a prospect
  (`name`, `phone`, `email?`, `source?`, `note?`, `preferredBatchId?`). Returns
  409 when demo classes are disabled for the course.
- `POST /api/admin/courses/{courseId}/demo/joiners/{joinerId}/decision`
  - Request: `{ "action": "approve" | "waitlist" | "reject" | "mark_attended", "batchId": "CRS-01-B1" }`
  - Enforces/surfaces `maxPerLearner` demo cap before admitting repeat demo joiners.
  - `approve` only changes the joiner's status. Enrolling is a separate
    `POST /learners` call; the dashboard composes the two so an approved demo
    attendee shows up in the learner list.

---

### 9. Contacts

One `contacts` row per person, shared by chat, orders, demos and manual entry.
Course membership is read from enrollments, never stored on the contact.

- `GET /api/admin/contacts?search=&limit=&offset=` — search name/phone/email.
- `POST /api/admin/contacts` — `{ name, phone, email?, source? }`; 409 when the
  phone already exists.
- `GET /api/admin/contacts/{contactId}` — contact plus lightweight enrollment
  references (course title, batch name, status, progress).

