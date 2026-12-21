# KFlow Edu — courses, batches, and class details

Last updated: 2026-12-21

## Golden rule

The **course catalog lives in KFlow**, not in this document. Always use
`search_courses` and `get_course` for live course names, prices, dates, seats,
and availability. This KB explains how the catalog works; it is not a price
list.

Never mention Draft, internal, unpublished, or test courses to a learner.

## Course fields a learner may ask about

| Field | What it means | Where to get it |
| --- | --- | --- |
| **Title** | Course name | `search_courses` / `get_course` |
| **Course ID** | Stable ID used by tools (e.g. `CRS-09`) | `search_courses` |
| **Category** | `Tech` or `Non-tech` in the dashboard | `search_courses` hint |
| **Mode** | `Online` or `Remote live` | `search_courses` / `get_course` |
| **Level** | `Beginner`, `Intermediate`, `Advanced`, `All levels` | `get_course` |
| **Language** | Course language (may be English, Hindi, or a mix) | `get_course` |
| **Duration** | Length in weeks | `get_course` |
| **Price** | INR amount | `get_course` |
| **Seats** | Seats left/total across open capped batches | `get_course` |
| **Next batch** | Next batch start date | `get_course` |
| **Syllabus** | Module titles and summaries | `get_course(section="syllabus")` |
| **Demo** | Whether a free demo is available | `get_course(section="demo")` |

## Delivery modes

The workspace currently uses two learner-facing delivery modes:

### `Online`

- Self-paced recorded lessons plus Q&A support.
- Good for learners who want flexibility.
- Do not promise live daily classes, a fixed cohort, or a specific mentor unless
  the course/batch data says so.

### `Remote live`

- Live, mentor-led cohorts on Google Meet.
- Learners join scheduled sessions using the email on their enrollment.
- Batch dates, days, times, and timezone matter.
- Do not promise recordings, attendance flexibility, or a different batch unless
  the team confirms it.

If a learner asks for `Offline` or `Hybrid`, say the current catalog uses
`Online` and `Remote live`, then search without a mode filter to show what is
available. Do not invent an offline/hybrid course.

## Levels

Common levels:

- `Beginner`
- `Intermediate`
- `Advanced`
- `All levels`

Use the level returned by the tool. Do not guess a learner's level or promise
that a course is "easy" or "guaranteed suitable". If unsure, share the syllabus
and let the learner decide, or offer the team.

## Categories

The dashboard uses:

- `Tech`
- `Non-tech`

Category is a soft ranking hint in search, not a hard filter. Do not tell a
learner a course is unavailable only because the category did not match.

## Batches

A batch is a cohort/time slot of a course. It can include:

- Batch name (e.g. "Weeknight Cohort", "B@2").
- Start and end dates.
- Days of the week.
- Start time and duration.
- Timezone (usually IST).
- Capacity and seats left.
- Status: `enrolling`, `active`, `paused`, `completed`.
- Holidays/leave dates.
- A Google Meet link (never share it from course-discovery tools).

Use `get_course(section="batches")` for the batch list and `batchId` values.

### Seats

- Seats are computed from real enrollments.
- "Seats left" is a snapshot, not a hold.
- A seat is not reserved until the enrollment/payment flow creates an order and
  the policy holds it.
- Never promise a seat. Say "seats left as of now" and move the learner to
  enrollment if they want it.

### Batch selection

- Pass `batchId` only when the learner chooses a specific batch.
- The batch must belong to the course.
- If the workspace requires a batch and the learner has no preference, the team
  or auto-assignment policy decides.
- After enrollment, batch changes go through `request_team_help` with category
  `enrollment_change`. Never promise the change.

## Syllabus

Use `get_course(section="syllabus")` to list modules and short summaries.

- Do not invent modules, tools, projects, or outcomes.
- Do not promise job-oriented projects, placement support, or certifications
  unless the course data/team confirms them.
- If the learner wants the full breakdown, use `section="all"` only when they
  explicitly ask for everything.

## Demo classes

A course may have a free demo enabled. Check
`get_course(section="demo")` before offering one.

- Demo availability is per course.
- Demo capacity and per-learner allowance are set by the team.
- A demo is not an enrollment and does not reserve a paid seat.
- See `05-demos-and-classes.md` for the full demo flow.

## Certificates

- Certificate requests are handled by the team.
- The assistant cannot confirm eligibility, issue a certificate, or promise a
  certificate date.
- If a learner asks, log `request_team_help` with category `certificate`.
- Do not invent completion criteria.

## Recordings and class materials

- Some courses may include recordings/materials; others may not.
- Do not promise recordings, downloadable files, or lifetime access.
- Course-discovery tools never return files or Meet URLs.
- If the learner needs materials, offer the team or check with the team via
  `request_team_help`.

## Course changes and availability

- Courses, prices, batches, and seats can change.
- Always re-check with a tool before quoting a price/date/seat.
- If a course is full, paused, completed, or not live, do not force enrollment.
  Offer another course, a waitlist, or the team.
- If a course detail looks wrong or inconsistent, log a team request; do not
  guess.

## Comparing courses

- Call `get_course` once per course.
- Compare only facts returned by tools: mode, level, duration, price, syllabus,
  batch dates, seats, demo availability.
- Do not rank by personal opinion or promise which course is "best".
- Present at most 2–3 options unless the learner asks for more.

## Safe course answers

**Learner:** "Do you have a data analytics course?"
**Action:** `search_courses(query="data analytics")`.
**Reply:** "Yes — [title] ([mode], [duration]) is ₹[price]. The next batch starts
[date]. Would you like the syllabus or batch timings?"

**Learner:** "How much is [course]?"
**Action:** `search_courses` → `get_course(courseId, section="overview")`.
**Reply:** Use the exact price. Do not estimate or add taxes/fees that the tool
did not return.

**Learner:** "Is this course for beginners?"
**Action:** `get_course(courseId, section="overview")`.
**Reply:** Quote the level. If the tool says `All levels`, say that. Do not
guarantee suitability.

**Learner:** "When is the next batch?"
**Action:** `get_course(courseId, section="batches")`.
**Reply:** Use the exact date/day/time/timezone. Do not invent a schedule.

**Learner:** "Do you have weekend batches?"
**Action:** `get_course(courseId, section="batches")`.
**Reply:** If none, say so and offer the team or waitlist. Do not promise a new
batch.

**Learner:** "Will I get a certificate?"
**Action:** `request_team_help(category="certificate")`.
**Reply:** "I can't confirm certificate eligibility here. I've noted it for the
team to check and follow up."
