from __future__ import annotations

from fastapi.testclient import TestClient

from kflow_api.services.api_keys import generate_api_key


def api_key_headers(client: TestClient) -> dict[str, str]:
    with client.app.state.session_factory() as db:
        _, raw_token = generate_api_key(db, name="Kipps agent", created_by=None)
    return {"Authorization": f"Bearer {raw_token}"}


def test_log_team_request_is_key_protected_and_idempotent(admin_client: TestClient) -> None:
    payload = {
        "category": "certificate",
        "request": "I completed the course but cannot access my certificate.",
        "phone": "+919876543210",
        "email": "learner@example.com",
        "idempotencyKey": "request:CH-2101:certificate",
    }
    unauthorized = admin_client.post("/api/tools/team_help", json=payload)
    assert unauthorized.status_code == 401

    headers = {**api_key_headers(admin_client), "X-Phone-Number": "+919876543210"}
    first = admin_client.post("/api/tools/team_help", json=payload, headers=headers)
    assert first.status_code == 200, first.text
    result = first.json()
    assert result["ok"] is True
    assert result["outcome"] == "logged"
    assert "REQ-" in result["message"]
    assert result["requestId"]

    retry = admin_client.post("/api/tools/team_help", json=payload, headers=headers)
    assert retry.status_code == 200, retry.text
    assert retry.json()["outcome"] == "idempotent"
    assert retry.json()["requestId"] == result["requestId"]
    assert retry.json()["message"] == result["message"]

    listing = admin_client.get("/api/admin/requests")
    assert listing.status_code == 200, listing.text
    assert len(listing.json()["requests"]) == 1
    row = listing.json()["requests"][0]
    assert row["phone"] == "+919876543210"
    assert row["email"] == "learner@example.com"
    assert row["request"] == payload["request"]

    tools_spec = admin_client.get("/api/tools/openapi.json").json()
    request_tool = tools_spec["paths"]["/api/tools/team_help"]["post"]
    assert request_tool["operationId"] == "request_team_help"


def test_request_team_help_rejects_a_phone_mismatch(admin_client: TestClient) -> None:
    response = admin_client.post(
        "/api/tools/team_help",
        json={
            "phone": "+919876543210",
            "request": "Please update my account email.",
        },
        headers={
            **api_key_headers(admin_client),
            "X-Phone-Number": "+919876543211",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is True
    assert body["outcome"] == "rejected"
    assert "Phone does not match" in body["message"]
    assert admin_client.get("/api/admin/requests").json()["requests"] == []


def test_tool_accepts_kipps_blank_optional_fields(admin_client: TestClient) -> None:
    headers = api_key_headers(admin_client)
    help_response = admin_client.post(
        "/api/tools/team_help",
        json={
            "request": "User wants help changing enrollment.",
            "category": "enrollment_change",
            "phone": "+918112248984",
            "email": "vinitnagar56@gmail.com",
            "idempotencyKey": "",
        },
        headers=headers,
    )
    assert help_response.status_code == 200, help_response.text
    assert help_response.json()["ok"] is True

    issue_response = admin_client.post(
        "/api/tools/report_issue",
        json={
            "severity": "normal",
            "issue": "Enrollment failed for CRS-12 with valid batch.",
            "courseId": "CRS-12",
            "phone": "+918112248984",
            "category": "enrollment",
            "batchId": "",
        },
        headers=headers,
    )
    assert issue_response.status_code == 200, issue_response.text
    assert issue_response.json()["ok"] is True


def test_resolving_request_records_teammate_and_reopen_clears_current_resolution(
    admin_client: TestClient,
) -> None:
    result = admin_client.post(
        "/api/tools/team_help",
        json={
            "request": "Please update my account email.",
            "phone": "+919876543211",
            "idempotencyKey": "request:email-change-1",
        },
        headers=api_key_headers(admin_client),
    )
    assert result.status_code == 200, result.text
    request_id = admin_client.get("/api/admin/requests").json()["requests"][0]["id"]

    resolved = admin_client.post(f"/api/admin/requests/{request_id}/resolve")
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolvedBy"]["name"] == "Admin"
    assert resolved.json()["resolvedAt"]

    reopened = admin_client.post(f"/api/admin/requests/{request_id}/reopen")
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["status"] == "open"
    assert reopened.json()["resolvedBy"] is None
    assert reopened.json()["resolvedAt"] is None


def test_idempotency_key_cannot_be_reused_for_another_request(admin_client: TestClient) -> None:
    headers = api_key_headers(admin_client)
    payload = {
        "request": "Please send the payment receipt.",
        "phone": "+919876543212",
        "idempotencyKey": "request:receipt-1",
    }
    assert admin_client.post("/api/tools/team_help", json=payload, headers=headers).status_code == 200
    changed = admin_client.post(
        "/api/tools/team_help",
        json={**payload, "request": "Please change my email."},
        headers=headers,
    )
    assert changed.status_code == 200, changed.text
    body = changed.json()
    assert body["ok"] is True
    assert body["outcome"] == "rejected"
    assert "already used for a different request" in body["message"]
    assert len(admin_client.get("/api/admin/requests").json()["requests"]) == 1
