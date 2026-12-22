from types import SimpleNamespace

from fastapi.testclient import TestClient

from kflow_api.services.enrollments import class_access_allowed


def test_recorded_refund_does_not_revoke_enrollment_access() -> None:
    policy = {"allowClassAccessWithoutPayment": False}
    assert class_access_allowed(SimpleNamespace(status="refunded"), policy) is True
    assert class_access_allowed(SimpleNamespace(status="partially_refunded"), policy) is True
    assert class_access_allowed(SimpleNamespace(status="pending"), policy) is False


def test_refund_intake_is_idempotent_and_claim_is_owned(admin_client: TestClient) -> None:
    options = admin_client.get("/api/admin/refunds/options", params={"phone": "+919876543210"})
    assert options.status_code == 200, options.text
    assert options.json()["contactName"] is None
    assert options.json()["orders"] == []

    payload = {
        "phone": "+919876543210",
        "courseTitle": "Network Engineering",
        "reasonCode": "not_as_described",
        "reason": "A listed module is missing from the course.",
        "idempotencyKey": "refund-test-intake-001",
    }
    first = admin_client.post("/api/admin/refunds", json=payload)
    assert first.status_code == 200, first.text
    created = first.json()
    assert created["status"] == "MANUAL_REVIEW"
    assert created["identityVerified"] is False
    assert created["orderId"] is None

    retry = admin_client.post("/api/admin/refunds", json=payload)
    assert retry.status_code == 200, retry.text
    assert retry.json()["id"] == created["id"]

    claim = admin_client.post(
        f"/api/admin/refunds/{created['id']}/actions",
        json={"action": "claim", "version": 1, "idempotencyKey": "refund-test-claim-001"},
    )
    assert claim.status_code == 200, claim.text
    assert claim.json()["owner"]["name"] == "Admin"
    assert claim.json()["history"][-1]["action"] == "claim"
