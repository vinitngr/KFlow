# Course Admin API (Target Contract)

> **Status:** Designed / **not implemented in `apps/api` yet**.  
> The Next.js dashboard currently runs these flows against local mock state (`apps/dashboard/hooks/kflow/use-course-slice.ts`). When the FastAPI course routes are implemented, wire them to the contracts below.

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
    { "name": "Course-syllabus.pdf", "kind": "PDF" }
  ]
}
```

Query/body flag `publish: boolean` (optional, default `false`) determines whether initial status is `"Live"` or `"Draft"`.

**Response (`201 Created`):** Full `Course` object with generated `id` (e.g. `CRS-05`).

---

### 2. Get Course Detail

`GET /api/admin/courses/{courseId}`

Returns the full `Course` aggregate: metadata, `batches[]`, `syllabus[]`, `files[]`, `learners[]` (with `attendance` map by `YYYY-MM-DD`), `demo` policy, and `demoJoiners[]`.

---

### 3. Publish Course

`POST /api/admin/courses/{courseId}/publish`

Transitions a `Draft` course to `Live`. If linked to a `demandId`, marks the demand item launched and triggers waitlist notification.

---

### 4. Batches, Schedules & Leave Dates

- `POST /api/admin/courses/{courseId}/batches` — Add a new time-slot batch (`CourseBatchInput`).
- `PATCH /api/admin/courses/{courseId}/batches/{batchId}` — Update `name`, `capacity`, `mentor`, `status`, or `schedule` (`startDate`, `endDate`, `days` `[0..6]`, `startTime`, `durationMinutes`, `timezone`, `meetUrl`).
- `POST /api/admin/courses/{courseId}/batches/{batchId}/holidays` — Add a leave date: `{ "date": "2026-12-25", "label": "Christmas" }`.
- `DELETE /api/admin/courses/{courseId}/batches/{batchId}/holidays/{date}` — Remove a leave date.

---

### 5. Learners, Batch Assignment & Meet Attendance

- `PATCH /api/admin/courses/{courseId}/learners/{learnerId}/batch` — Assign or reassign a learner's cohort: `{ "batchId": "CRS-01-B1" }` (or `null`).
- `POST /api/admin/courses/{courseId}/batches/{batchId}/sync-attendance` — Sync Google Meet join logs for the latest scheduled session and mark `present` / `absent` on each enrolled learner's `attendance[YYYY-MM-DD]` map.

---

### 6. Syllabus & Assets

- `POST /api/admin/courses/{courseId}/syllabus` — Append a syllabus module (`SyllabusModuleInput`).
- `DELETE /api/admin/courses/{courseId}/syllabus/{moduleId}` — Remove a module and re-index `order`.
- `POST /api/admin/courses/{courseId}/files` — Register/upload a course asset (`{ "name": "...", "kind": "PDF" }`).
- `DELETE /api/admin/courses/{courseId}/files/{fileId}` — Remove an asset.

---

### 7. Bulk Course Broadcast & Nudge (WhatsApp)

- `POST /api/admin/courses/{courseId}/broadcast`
  - Request: `{ "audience": "all" | "<batchId>", "subject": "Tonight's Meet link", "message": "..." }`
  - Idempotency key recommended (`Idempotency-Key` header).
  - Outbound WhatsApp delivery delegates to `packages/kipps-client/` (**wire shape TBD**).
- `POST /api/admin/courses/{courseId}/nudge-stalled` — Send a check-in nudge to stalled learners.

---

### 8. Demo Class Policy & Joiner Register

- `PATCH /api/admin/courses/{courseId}/demo` — Update `enabled`, `maxPerLearner`, `capacity`, `meetUrl`, `nextSession`.
- `POST /api/admin/courses/{courseId}/demo/joiners/{joinerId}/decision`
  - Request: `{ "action": "approve" | "waitlist" | "reject" | "mark_attended", "batchId": "CRS-01-B1" }`
  - Enforces/surfaces `maxPerLearner` demo cap before admitting repeat demo joiners.
