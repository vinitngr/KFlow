"""Shared helpers for course route tests.

Not a test module: pytest only imports `test_*` files, but helpers imported
into a test module are still usable.
"""

from __future__ import annotations

import re
from typing import Any

from fastapi.testclient import TestClient

SETUP_TOKEN = re.compile(r"token=([\w-]+)")


def course_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": "Applied AI Workflows for Ops Teams",
        "category": "Tech",
        "mode": "Remote live",
        "level": "Intermediate",
        "language": "English + Hindi",
        "instructor": "Aarav Mehta",
        "description": "Hands-on cohort for operations teams.",
        "tags": ["Live cohort", "WhatsApp support"],
        "price": 2999,
        "seats": 30,
        "durationWeeks": 6,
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
                    "holidays": [],
                },
            }
        ],
        "syllabus": [
            {
                "title": "Foundations & setup",
                "summary": "Core concepts and environment walkthrough.",
                "topics": ["Orientation", "First exercise"],
                "sessions": 2,
                "status": "published",
            }
        ],
        "demo": {
            "enabled": True,
            "maxPerLearner": 1,
            "capacity": 25,
            "meetUrl": "https://meet.google.com/kflow-demo",
            "nextSession": "2026-12-15T18:00",
        },
        "assets": [{"name": "Course-syllabus.pdf", "kind": "PDF"}],
    }
    payload.update(overrides)
    return payload


def create_course(client: TestClient, **overrides: Any) -> dict[str, Any]:
    response = client.post("/api/admin/courses", json=course_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()["course"]


def login_as_member(admin_client: TestClient, client: TestClient) -> TestClient:
    """Invite a Member and sign them in on `client`.

    `admin_client` and `client` are the same TestClient (one cookie jar), so
    the owner session is replaced: do owner-only work before calling this."""
    response = admin_client.post(
        "/api/admin/team",
        json={"email": "member@example.com", "name": "Member", "role": "Member"},
    )
    assert response.status_code == 200, response.text
    token = SETUP_TOKEN.search(response.json()["setupUrl"]).group(1)
    assert client.post(
        "/api/auth/setup-password", json={"token": token, "password": "member-password-1"}
    ).status_code == 200
    assert client.post(
        "/api/auth/login", json={"email": "member@example.com", "password": "member-password-1"}
    ).status_code == 200
    return client
