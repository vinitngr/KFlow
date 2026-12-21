# Data model (simplified)

Every table except `organizations` carries `org_id` defaulting to the seeded
default organisation (id = 1). Single organisation: no tenant ids on the wire.

```mermaid
erDiagram
  ORGANIZATIONS ||--o{ USERS : has
  ORGANIZATIONS ||--|| WORKSPACE_SETTINGS : configures
  USERS ||--|| TEAM_PROFILES : profile
  USERS ||--o{ API_KEYS : creates

  CONTACTS ||--o{ CONTACT_TAGS : tagged
  TAGS ||--o{ CONTACT_TAGS : labels

  CONTACTS ||--o{ ENROLLMENTS : enrols
  COURSES ||--o{ ENROLLMENTS : includes
  COURSES ||--o{ COURSE_BATCHES : schedules
  COURSE_BATCHES ||--o{ ENROLLMENTS : groups
  COURSES ||--o{ COURSE_SYLLABUS : outlines
  COURSES ||--o{ COURSE_ASSETS : stores
  COURSES ||--o{ DEMO_JOINERS : demo

  CONTACTS ||--o{ ORDERS : places
  COURSES ||--o{ ORDERS : sells
  ORDERS ||--o{ PAYMENT_EVENTS : records

  CONTACTS ||--o{ DEMAND_ENTRIES : asks
  DEMAND_TOPICS ||--o{ DEMAND_ENTRIES : aggregates

  CONTACTS ||--o{ REFUND_REQUESTS : requests
  ORDERS ||--o{ REFUND_REQUESTS : refunds
  REFUND_REQUESTS ||--o{ REFUND_COMMANDS : audited

  CONTACTS ||--o{ TEAM_REQUESTS : needs_help
  CONTACTS ||--o{ ESCALATIONS : escalated
  USERS ||--o{ ESCALATIONS : assigned
  USERS ||--o{ MEMBER_NOTIFICATIONS : notified
```

Key tables:

| Area | Tables |
| --- | --- |
| Auth + workspace | `organizations`, `users`, `auth_sessions`, `password_tokens`, `workspace_settings`, `api_keys`, `bootstrap_state`, `team_profiles` |
| Contacts + tags | `contacts`, `tags`, `contact_tags` |
| Catalog | `courses`, `course_batches`, `course_syllabus`, `course_assets`, `demo_joiners` |
| Learning | `enrollments`, `attendance` |
| Money | `orders`, `payment_events` |
| Demand | `demand_topics`, `demand_entries` |
| Support | `team_requests`, `escalations`, `member_notifications` |
| Refunds | `refund_requests`, `refund_commands` |
| Audit | `activity_events` |

The database is SQLite by default (`KFLOW_DATABASE_URL`), anchored at the repo
root in `data/kflow.db`. `bootstrap.py` applies small idempotent column patches
for existing dev databases; production migrations (Alembic) are future work.
