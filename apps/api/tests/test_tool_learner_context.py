from fastapi.testclient import TestClient

from kflow_db import Contact, DemoJoiner, Enrollment, Order, RefundRequest
from tests.course_fixtures import create_course
from tests.test_tool_courses_routes import api_key_headers


def test_context_is_phone_scoped_and_hides_private_fields(admin_client: TestClient) -> None:
    course = create_course(admin_client, title="Applied AI Workflows")
    other_course = create_course(admin_client, title="Private English")
    with admin_client.app.state.session_factory() as db:
        own = Contact(name="Own", phone="+919000000001")
        other = Contact(name="Other", phone="+919000000002")
        db.add_all([own, other])
        db.flush()
        db.add_all([
            Enrollment(contact_id=own.id, course_id=course["id"], status="active"),
            Order(id="own-order", contact_id=own.id, course_id=course["id"], status="paid", amount=2999, payment_url="https://secret.example/pay"),
            DemoJoiner(course_id=course["id"], name="Own", phone=own.phone, status="pending", note="private staff note"),
            RefundRequest(id="own-refund", phone=own.phone, conversation_phone=own.phone, contact_id=own.id, order_id="own-order", course_id=course["id"], course_title=course["title"], reason_code="other", reason="private reason", status="MANUAL_REVIEW", intake_key="intake-own", idempotency_key="idem-own", request_hash="hash-own"),
            Enrollment(contact_id=other.id, course_id=other_course["id"]),
            RefundRequest(id="other-refund", phone=other.phone, conversation_phone=other.phone, contact_id=other.id, course_id=other_course["id"], course_title=other_course["title"], reason_code="other", reason="private", status="MANUAL_REVIEW", intake_key="intake-other", idempotency_key="idem-other", request_hash="hash-other"),
        ])
        db.commit()
    headers = api_key_headers(admin_client)
    response = admin_client.post("/api/tools/get_learner_context", json={"phone": "9000000001", "section": "all", "query": "AI"}, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["found"] is True
    assert "matches" not in body
    text = body["result"]
    assert "Applied AI Workflows" in text
    assert "enrollment: active" in text
    assert "progress 0%" in text
    assert "payment: paid ₹2,999" in text
    assert "refund: in review" in text
    assert "Demo for Applied AI Workflows is not an enrollment" not in text
    assert "Already enrolled in Applied AI Workflows" in text
    assert "Refund for Applied AI Workflows is under review" in text
    assert "secret.example" not in response.text
    assert "private" not in response.text
    assert other_course["id"] not in response.text
    assert "other-refund" not in response.text

    missing = admin_client.post("/api/tools/get_learner_context", json={"phone": "9000000001", "courseId": other_course["id"]}, headers=headers)
    assert missing.status_code == 200
    missing_body = missing.json()
    assert missing_body["found"] is False
    assert "No stored course, demo, payment, or refund records" in missing_body["result"]
    assert "does not prove they never paid" in missing_body["result"]
    assert "matches" not in missing_body


def test_context_json_format_keeps_structured_matches(admin_client: TestClient) -> None:
    course = create_course(admin_client, title="Applied AI Workflows")
    with admin_client.app.state.session_factory() as db:
        own = Contact(name="Own", phone="+919000000001")
        db.add(own)
        db.flush()
        db.add_all([
            Enrollment(contact_id=own.id, course_id=course["id"], status="active", progress=40),
            Order(id="own-order", contact_id=own.id, course_id=course["id"], status="paid", amount=2999, payment_url="https://secret.example/pay"),
            DemoJoiner(course_id=course["id"], name="Own", phone=own.phone, status="pending", note="private staff note"),
            RefundRequest(id="own-refund", phone=own.phone, conversation_phone=own.phone, contact_id=own.id, order_id="own-order", order_key="own-order", course_id=course["id"], course_title=course["title"], reason_code="other", reason="private reason", status="MANUAL_REVIEW", amount=2999, progress=40, intake_key="intake-own", idempotency_key="idem-own", request_hash="hash-own"),
        ])
        db.commit()
    headers = api_key_headers(admin_client)
    response = admin_client.post(
        "/api/tools/get_learner_context",
        json={"phone": "9000000001", "section": "all", "format": "json"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["found"] is True
    assert "result" not in body
    match = body["matches"][0]
    assert match["courseId"] == course["id"]
    assert match["enrollments"][0]["status"] == "active"
    assert match["demos"][0]["status"] == "pending"
    assert match["payments"][0]["status"] == "paid"
    assert match["refunds"][0]["status"] == "MANUAL_REVIEW"
    assert "secret.example" not in response.text
    assert "private" not in response.text


def test_context_summary_section_still_renders_guardrail_notes(admin_client: TestClient) -> None:
    course = create_course(admin_client, title="Applied AI Workflows")
    with admin_client.app.state.session_factory() as db:
        own = Contact(name="Own", phone="+919000000001")
        db.add(own)
        db.flush()
        db.add_all([
            Enrollment(contact_id=own.id, course_id=course["id"], status="dropped", progress=10),
            Order(id="own-order", contact_id=own.id, course_id=course["id"], status="paid", amount=2999),
        ])
        db.commit()
    headers = api_key_headers(admin_client)
    response = admin_client.post("/api/tools/get_learner_context", json={"phone": "9000000001"}, headers=headers)
    assert response.status_code == 200, response.text
    text = response.json()["result"]
    assert "status: enrollment: dropped; payment: paid" in text
    assert "was dropped — mention it only if the learner asks" in text
    assert "Paid for Applied AI Workflows with no enrollment on record" not in text


def test_context_requires_key_and_valid_filter(client: TestClient) -> None:
    assert client.post("/api/tools/get_learner_context", json={"phone": "+919000000001"}).status_code == 401
    headers = api_key_headers(client)
    response = client.post("/api/tools/get_learner_context", json={"phone": "+919000000001", "query": "AI", "courseId": "x"}, headers=headers)
    assert response.status_code == 422
