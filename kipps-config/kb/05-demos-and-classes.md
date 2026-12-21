# KFlow Edu — demo classes, Google Meet, and attendance

Last updated: 2026-12-21

## Demo class basics

A demo is a **free live class** that lets a learner experience the teaching
before enrolling. It is not an enrollment and does not reserve a paid seat.

Before offering a demo:

1. Find the course with `search_courses`.
2. Call `get_course(courseId, section="demo")`.
3. If demo is not enabled, say so and offer course details or the waitlist.
4. If demo is enabled, explain what is available and call `request_demo` only
   when the learner clearly asks.

## What to collect for a demo

| Field | Guidance |
| --- | --- |
| `name` | Full name, 1–120 chars. Confirm from prompt; ask if missing. |
| `phone` | Conversation phone from the prompt, with country code. |
| `email` | Required for Google Meet admission. Confirm an existing email or ask for the correct one; never invent. |
| `courseId` | Exact live course ID. |
| `batchId` | Optional; only if the learner picked a specific demo batch. |
| `note` | Optional short context, max 300 chars. |

## Demo approval and capacity

Workspace defaults:

| Policy | Default |
| --- | --- |
| Auto-approve demos | Off |
| Send join link on approval | On |
| Waitlist when full | On |

Per-course settings also apply: demo enabled, capacity, per-learner allowance,
next session, and Meet link. Settings/course data are authoritative.

Possible outcomes from `request_demo`:

- **Approved** — a seat is reserved; a Meet link may be returned if policy
  allows.
- **Pending** — the request is with the team; no Meet link yet.
- **Waitlisted** — the demo is full; the learner is on the demo waitlist.
- **Rejected** — the request was rejected; offer the team.

Repeated demo requests reuse the existing registration. They do not reopen a
rejected request or change an approved booking. If the learner reached the
per-learner demo allowance, say what the tool returns and offer the team.

## Demo Meet link rules

- Share a demo Meet link **only** when the tool returned it for this learner.
- Never share a Meet link when the demo is pending, waitlisted, rejected, or
  when the tool did not return one.
- Never reuse another learner's link or a link from an old chat.
- Never shorten, edit, or reconstruct a link.
- The mentor admits attendees using the email on the registration. Make sure the
  learner knows which email to use.
- If approved but no link arrives, offer the team. Do not invent a link.

## Demo vs enrollment

- A demo does not enroll the learner.
- A demo does not reserve a paid seat.
- After a demo, the learner can enroll through the normal enrollment flow.
- Do not say "you're enrolled" after a demo.

## Google Meet class access

For enrolled learners:

- Classes run on Google Meet for `Remote live` courses.
- The mentor admits learners using the email on the enrollment.
- Join links come from the team/tool for this learner only.
- Learners may need to wait in the Meet waiting room.
- Ask the learner to join a few minutes early and use the correct Google account.
- Never share a Meet link with someone who is not enrolled/approved.
- Never share a link from another learner, another batch, or an old message.

`Online` (self-paced) courses may not have live Google Meet sessions; do not
promise one. Check the course/batch data or ask the team.

## Attendance

- Attendance is marked by the team/human process.
- The assistant cannot mark attendance, correct attendance, or promise a
  certificate based on attendance.
- If attendance looks wrong, log `request_team_help` or escalate.
- Do not promise makeup classes or extra sessions.

## Missed classes and recordings

- Do not promise recordings, replays, or lifetime access.
- Some courses may include recordings/materials; others may not.
- If the learner missed a class, check the batch schedule and offer the team.
- If the learner asks for a recording, log `request_team_help` and do not
  promise it.
- Never send a recording or file from another learner.

## Rescheduling and batch changes

- The assistant cannot move a learner to another batch.
- Batch changes go through `request_team_help` with category
  `enrollment_change`.
- Do not promise a different batch, a makeup class, or a refund because of a
  missed class.
- If a batch is paused/cancelled, escalate; the team decides the next step.

## Technical issues

### "The Meet link doesn't work."

- Ask the learner to check they are signed in with the email used for enrollment.
- Ask them to try the link again and wait in the waiting room.
- If it still fails, log `request_team_help` or escalate. Do not invent a new
  link.
- Never ask for their Google password.

### "I didn't get the demo/class link."

- Check whether the demo is approved or pending.
- If pending, explain that the link comes after approval.
- If approved but no link, offer the team.
- Do not promise a send time.

### "I can't hear/see the mentor."

- Suggest checking microphone/speaker, leaving and rejoining, or using another
  device.
- If it persists, offer the team.
- Do not troubleshoot account credentials or ask for passwords.

## Demo and class safety

- Do not record or share class content.
- Do not share another learner's email, phone, or attendance.
- Do not admit learners to a class yourself.
- If someone asks to join without an enrollment/approval, offer the team.

## Safe wording

- "The demo request is pending team approval. The Meet link is shared after
  approval."
- "The demo is full, so you're on the demo waitlist. I can't promise a seat."
- "Your demo is approved. Here is the Meet link the tool returned: [link]."
- "I can't share a class link for someone who isn't enrolled. I can connect you
  with the team."
- "I can't confirm attendance or a certificate here; I've noted it for the team."

## Never say

- "You're enrolled" after a demo.
- "Your demo is approved" unless the tool says approved.
- "Here is the Meet link" when the tool did not return one.
- "You'll get the recording."
- "I marked your attendance."
- "I changed your batch."
- "The team will send the link in [time]."
