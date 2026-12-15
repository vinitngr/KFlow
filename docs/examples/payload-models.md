# Build payloads from models, not literals

A request or response body is a **Pydantic model** that we import and construct.
The JSON never appears as a dict literal in a route or service.

Why: the wire shape lives in exactly one file, renaming a field becomes a type
error instead of a silently dropped key, the OpenAPI schema is generated from
the same class the tests assert against, and the route reads like the contract.

This is the useful part of a schema-first codebase (like the Crossplane-style
reference), without the deep per-version folder tree. Our models are flat
modules under a schema home — see the schema-homes table in `AGENTS.md`.

## Before — inline dicts

```python
# routes/admin/lessons.py
@router.get("/courses/{course_id}/lessons")
def list_lessons(course_id: str, db: Session = Depends(get_db)) -> dict:
    course = course_or_404(db, course_id)
    return {
        "ok": True,
        "lessons": [
            {
                "id": lesson.id,
                "title": lesson.title,
                "startAt": lesson.start_at.isoformat() if lesson.start_at else None,
                "tutor": lesson.tutor,
            }
            for lesson in course.lessons
        ],
    }
```

Problems: the shape is invisible to FastAPI (no `response_model`, no OpenAPI
contract), a renamed column silently changes the payload, and every test has to
re-describe the same keys.

## After — import the model

```python
# schemas/course_outputs.py
class LessonOut(BaseModel):
    id: str
    title: str
    startAt: datetime | None = None
    tutor: str | None = None


class LessonListResponse(OkResponse):
    lessons: list[LessonOut]


# services/course_serializers.py
def lesson_out(lesson: Lesson) -> LessonOut:
    """One place maps the DB row to the wire shape."""
    return LessonOut(
        id=lesson.id,
        title=lesson.title,
        startAt=lesson.start_at,
        tutor=lesson.tutor,
    )


# routes/admin/lessons.py
@router.get("/courses/{course_id}/lessons", response_model=LessonListResponse)
def list_lessons(course_id: str, db: Session = Depends(get_db)) -> LessonListResponse:
    course = course_or_404(db, course_id)
    return LessonListResponse(lessons=[lesson_out(lesson) for lesson in course.lessons])
```

Now the route validates against the model, the OpenAPI page documents the real
fields, and the serializer is the only code that knows column names.

## Rules of thumb

1. The model lives in the owning schema home (see `AGENTS.md`). Do not define a
   one-off model inside a route to dodge that.
2. Build it with keyword arguments in a `*_out` / `*_in` helper in `services/`.
   Routes call the helper; they do not map rows.
3. Annotate the handler (`-> LessonListResponse`) and set `response_model` so
   FastAPI enforces the shape.
4. Optional and nullable are explicit (`str | None = None`), never "the key is
   sometimes missing" by building the dict conditionally.
5. If a shape is genuinely open-ended (a third-party payload we do not control),
   it belongs to that owner's schema home and still gets a model — never an
   anonymous dict.

## Not covered yet

A few infrastructure payloads predate this rule and are listed in
`docs/TODO.md` Part 5 (typed error envelope, health response, tools OpenAPI
assembly, log extras). New code follows the rule above; the cleanup lands in
that part.
