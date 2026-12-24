from fastapi.testclient import TestClient
from sqlalchemy import func, select

from kflow_db import Contact, Order, RefundRequest
from tests.course_fixtures import create_course
from tests.test_tool_courses_routes import api_key_headers

STATUS_PATH = "/api/tools/refund_status"
CREATE_PATH = "/api/tools/create_refund_request"


def _seed_claims(admin_client: TestClient):
    course = create_course(admin_client, title="Excel & Power BI for Finance Teams")
    with admin_client.app.state.session_factory() as db:
        own = Contact(name="Own", phone="+919000000001")
        other = Contact(name="Other", phone="+919000000002")
        db.add_all([own, other])
        db.flush()
        db.add_all([
            Order(id="ord-own", contact_id=own.id, course_id=course["id"], status="paid", amount=2999),
            RefundRequest(
                id="RFD-own", phone=own.phone, conversation_phone=own.phone, contact_id=own.id,
                order_id="ord-own", order_key="ord-own", course_id=course["id"],
                course_title=course["title"], reason_code="schedule_conflict",
                reason="Clashes with my work shift", proof="secret upi ref",
                status="MANUAL_REVIEW", amount=2999, decision_note="internal reviewer note",
                intake_key="intake-own", idempotency_key="idem-own", request_hash="hash-own",
            ),
            RefundRequest(
                id="RFD-other", phone=other.phone, conversation_phone=other.phone,
                contact_id=other.id, course_id=course["id"], course_title=course["title"],
                reason_code="other", reason="private reason", status="DECLINED",
                decision_note="policy excluded",
                intake_key="intake-other", idempotency_key="idem-other", request_hash="hash-other",
            ),
        ])
        db.commit()
    return course


def test_refund_status_returns_structured_claims_and_hides_private_data(admin_client: TestClient) -> None:
    _seed_claims(admin_client)
    headers = api_key_headers(admin_client)
    response = admin_client.post(STATUS_PATH, json={"phone": "+919000000001"}, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is True
    assert body["outcome"] == "status"
    assert body["message"] == "Refund status for +919000000001: 1 claim."
    claim = body["claims"][0]
    assert claim["refundId"] == "RFD-own"
    assert claim["courseTitle"] == "Excel & Power BI for Finance Teams"
    assert claim["status"] == "MANUAL_REVIEW"
    assert claim["statusLabel"] == "in review"
    assert claim["amount"] == 2999
    assert claim["currency"] == "INR"
    assert claim["orderId"] == "ord-own"
    assert claim["reasonCode"] == "schedule_conflict"
    assert claim["reason"] == "Clashes with my work shift"
    assert claim["nextStep"] == "The team is reviewing your request."
    assert claim["decisionReason"] is None
    assert any("do not promise approval" in note for note in body["notes"])
    assert "internal reviewer note" not in response.text
    assert "secret upi ref" not in response.text
    assert "RFD-other" not in response.text
    assert "private reason" not in response.text
    assert "policy excluded" not in response.text


def test_refund_status_empty_and_unknown_request_id_are_results(admin_client: TestClient) -> None:
    _seed_claims(admin_client)
    headers = api_key_headers(admin_client)
    empty = admin_client.post(STATUS_PATH, json={"phone": "+919000000099"}, headers=headers)
    assert empty.status_code == 200, empty.text
    empty_body = empty.json()
    assert empty_body["outcome"] == "not_found"
    assert "No refund request found for this conversation" in empty_body["message"]
    assert any("create_refund_request" in note for note in empty_body["notes"])
    assert any("do not say a refund is in progress" in note for note in empty_body["notes"])

    hidden = admin_client.post(
        STATUS_PATH, json={"phone": "+919000000001", "requestId": "RFD-other"}, headers=headers
    )
    assert hidden.status_code == 200, hidden.text
    hidden_body = hidden.json()
    assert hidden_body["outcome"] == "not_found"
    assert "No refund request with ID RFD-other was found" in hidden_body["message"]
    assert any("Do not reveal whether that ID exists" in note for note in hidden_body["notes"])
    assert "policy excluded" not in hidden.text


def test_refund_status_phone_mismatch_is_a_text_result(admin_client: TestClient) -> None:
    _seed_claims(admin_client)
    headers = {**api_key_headers(admin_client), "X-Phone-Number": "+919000000002"}
    response = admin_client.post(STATUS_PATH, json={"phone": "+919000000001"}, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["outcome"] == "phone_mismatch"
    assert "doesn't match this conversation" in body["message"]
    assert "RFD-own" not in response.text


def test_create_refund_request_reports_created_then_existing(admin_client: TestClient) -> None:
    course = create_course(admin_client, title="Applied AI Workflows")
    with admin_client.app.state.session_factory() as db:
        own = Contact(name="Own", phone="+919000000001")
        db.add(own)
        db.flush()
        db.add(Order(id="ord-own", contact_id=own.id, course_id=course["id"], status="paid", amount=2999))
        db.commit()
    headers = api_key_headers(admin_client)
    payload = {
        "phone": "+919000000001",
        "orderId": "ord-own",
        "reasonCode": "not_as_described",
        "reason": "A listed module is missing",
        "idempotencyKey": "refund-tool-create-001",
    }
    first = admin_client.post(CREATE_PATH, json=payload, headers=headers)
    assert first.status_code == 200, first.text
    first_body = first.json()
    assert first_body["outcome"] == "created"
    assert "recorded" in first_body["message"]
    assert first_body["courseTitle"] == "Applied AI Workflows"
    claim = first_body["claim"]
    assert claim["status"] == "MANUAL_REVIEW"
    assert claim["statusLabel"] == "in review"
    assert claim["orderId"] == "ord-own"
    assert claim["amount"] == 2999
    assert claim["nextStep"] == "The team is reviewing your request."
    assert any("No automatic WhatsApp confirmation was sent." in note for note in first_body["notes"])
    assert any("do not promise approval" in note for note in first_body["notes"])
    with admin_client.app.state.session_factory() as db:
        rows = list(db.scalars(select(RefundRequest)))
        assert len(rows) == 1
        refund_id = rows[0].id
    assert first_body["refundId"] == refund_id
    assert claim["refundId"] == refund_id

    retry = admin_client.post(CREATE_PATH, json=payload, headers=headers)
    assert retry.status_code == 200, retry.text
    retry_body = retry.json()
    assert retry_body["outcome"] == "existing"
    assert "already has a refund request for this purchase — no new request was created" in retry_body["message"]
    assert any("do not submit another request for the same purchase" in note for note in retry_body["notes"])

    different_key = admin_client.post(
        CREATE_PATH, json={**payload, "idempotencyKey": "refund-tool-create-002"}, headers=headers
    )
    assert different_key.status_code == 200, different_key.text
    assert different_key.json()["outcome"] == "existing"
    assert "already has a refund request for this purchase" in different_key.json()["message"]
    with admin_client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(RefundRequest)) == 1


def test_create_refund_request_matches_paid_order_by_course_title(admin_client: TestClient) -> None:
    course = create_course(admin_client, title="Fraud Analysis Using SQL")
    with admin_client.app.state.session_factory() as db:
        own = Contact(name="Own", phone="+919000000001")
        db.add(own)
        db.flush()
        db.add(Order(id="ord-fraud", contact_id=own.id, course_id=course["id"], status="paid", amount=4000))
        db.commit()
    headers = api_key_headers(admin_client)
    response = admin_client.post(
        CREATE_PATH,
        json={
            "phone": "+919000000001",
            "courseTitle": "Fraud Analysis Using SQL",
            "reasonCode": "schedule_conflict",
            "reason": "Work schedule changed",
            "idempotencyKey": "refund-tool-title-match-001",
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["outcome"] == "created"
    assert body["claim"]["orderId"] == "ord-fraud"
    assert body["claim"]["amount"] == 4000
    with admin_client.app.state.session_factory() as db:
        row = db.scalar(select(RefundRequest).where(RefundRequest.order_id == "ord-fraud"))
        assert row is not None
        assert row.course_id == course["id"]
        assert row.amount == 4000


def test_verify_attaches_paid_order_after_course_was_deleted(admin_client: TestClient) -> None:
    course = create_course(admin_client, title="Deleted Course")
    created = admin_client.post(
        "/api/admin/refunds",
        json={
            "phone": "+919000000077",
            "courseTitle": "Deleted Course",
            "reasonCode": "schedule_conflict",
            "reason": "Work schedule changed",
            "idempotencyKey": "refund-deleted-course-001",
        },
    )
    assert created.status_code == 200, created.text
    refund_id = created.json()["id"]
    with admin_client.app.state.session_factory() as db:
        contact = Contact(name="Learner", phone="+919000000077")
        db.add(contact)
        db.flush()
        db.add(Order(id="ord-deleted", contact_id=contact.id, course_id=course["id"], status="paid", amount=4000))
        db.commit()
    deleted = admin_client.delete(f"/api/admin/courses/{course['id']}")
    assert deleted.status_code == 200, deleted.text
    claim = admin_client.post(
        f"/api/admin/refunds/{refund_id}/actions",
        json={"action": "claim", "version": 1, "idempotencyKey": "refund-deleted-claim-001"},
    )
    assert claim.status_code == 200, claim.text
    verified = admin_client.post(
        f"/api/admin/refunds/{refund_id}/actions",
        json={
            "action": "verify", "version": 2, "idempotencyKey": "refund-deleted-verify-001",
            "orderId": "ord-deleted", "identityVerified": False, "proofVerified": False,
            "note": "Payment record checked; course row was deleted.",
        },
    )
    assert verified.status_code == 200, verified.text
    body = verified.json()
    assert body["orderId"] == "ord-deleted"
    assert body["amount"] == 4000
    assert body["courseTitle"] == "Deleted Course"


def test_create_refund_request_expected_outcomes_are_text_results(admin_client: TestClient) -> None:
    headers = api_key_headers(admin_client)
    missing = admin_client.post(
        CREATE_PATH,
        json={
            "phone": "+919000000001",
            "reason": "Changed my mind about the course",
            "idempotencyKey": "refund-tool-missing-001",
        },
        headers=headers,
    )
    assert missing.status_code == 200, missing.text
    missing_body = missing.json()
    assert missing_body["outcome"] == "missing_reference"
    assert "I need the course name, course ID, or order reference" in missing_body["message"]
    assert any("do not tell the learner a request was recorded" in note for note in missing_body["notes"])
    with admin_client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(RefundRequest)) == 0

    unmatched = admin_client.post(
        CREATE_PATH,
        json={
            "phone": "+919000000001",
            "courseTitle": "Network Engineering",
            "reason": "The listed module is missing",
            "idempotencyKey": "refund-tool-unmatched-001",
        },
        headers=headers,
    )
    assert unmatched.status_code == 200, unmatched.text
    unmatched_body = unmatched.json()
    assert unmatched_body["outcome"] == "created"
    assert "recorded" in unmatched_body["message"]
    assert unmatched_body["courseTitle"] == "Network Engineering"
    assert unmatched_body["claim"]["orderId"] is None
    assert unmatched_body["claim"]["amount"] is None
    assert any("No paid order is matched yet" in note for note in unmatched_body["notes"])
    assert any("do not tell the learner it is approved" in note for note in unmatched_body["notes"])

    mismatch = admin_client.post(
        CREATE_PATH,
        json={
            "phone": "+919000000001",
            "courseTitle": "Network Engineering",
            "reason": "The listed module is missing",
            "idempotencyKey": "refund-tool-mismatch-001",
        },
        headers={**headers, "X-Phone-Number": "+919000000002"},
    )
    assert mismatch.status_code == 200, mismatch.text
    assert mismatch.json()["outcome"] == "phone_mismatch"
    assert "doesn't match this conversation" in mismatch.json()["message"]


def test_create_refund_request_does_not_leak_foreign_conversation_claim(admin_client: TestClient) -> None:
    course = create_course(admin_client, title="Excel & Power BI for Finance Teams")
    with admin_client.app.state.session_factory() as db:
        a = Contact(name="A", phone="+919000000001")
        b = Contact(name="B", phone="+919000000002")
        db.add_all([a, b])
        db.flush()
        db.add(Order(id="ord-a", contact_id=a.id, course_id=course["id"], status="paid", amount=4999))
        db.commit()
    headers = api_key_headers(admin_client)
    first = admin_client.post(
        CREATE_PATH,
        json={
            "phone": "+919000000001",
            "orderId": "ord-a",
            "reason": "A listed module is missing",
            "idempotencyKey": "refund-tool-owner-001",
        },
        headers=headers,
    )
    assert first.status_code == 200, first.text
    assert first.json()["outcome"] == "created"
    assert "recorded" in first.json()["message"]

    foreign = admin_client.post(
        CREATE_PATH,
        json={
            "phone": "+919000000002",
            "refundPhone": "+919000000001",
            "orderId": "ord-a",
            "reason": "Trying the same order from another chat",
            "idempotencyKey": "refund-tool-foreign-001",
        },
        headers=headers,
    )
    assert foreign.status_code == 200, foreign.text
    foreign_body = foreign.json()
    assert foreign_body["outcome"] == "foreign_claim"
    assert foreign_body["refundId"] is None
    assert foreign_body["claim"] is None
    assert foreign_body["claims"] == []
    assert "belongs to a different conversation" in foreign_body["message"]
    assert "must verify ownership" in foreign_body["message"]
    assert "RFD-" not in foreign.text
    assert "₹4,999" not in foreign.text
    assert "in review" not in foreign.text
    assert "ord-a" not in foreign.text
    with admin_client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(RefundRequest)) == 1
