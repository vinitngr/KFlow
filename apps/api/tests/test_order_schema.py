from __future__ import annotations

import pytest
from kflow_db import (
    Base,
    Contact,
    Course,
    CourseBatch,
    Enrollment,
    Order,
    PaymentEvent,
    create_engine_from_url,
    create_session_factory,
)
from sqlalchemy.exc import IntegrityError


def test_orders_and_payment_events_round_trip() -> None:
    engine = create_engine_from_url("sqlite://")
    Base.metadata.create_all(engine)
    Session = create_session_factory(engine)

    with Session() as db:
        contact = Contact(name="Asha Rao", phone="+919999999999", email="asha@example.com")
        course = Course(title="Python", category="Tech", mode="Online", price=4999, status="Live")
        db.add_all([contact, course])
        db.flush()
        batch = CourseBatch(course_id=course.id, name="Evening", capacity=30, status="enrolling")
        db.add(batch)
        db.flush()
        enrollment = Enrollment(
            contact_id=contact.id, course_id=course.id, batch_id=batch.id, source="order"
        )
        db.add(enrollment)
        db.flush()

        order = Order(
            contact_id=contact.id,
            course_id=course.id,
            batch_id=batch.id,
            enrollment_id=enrollment.id,
            amount=course.price,
            idempotency_key="enroll:+919999999999:CRS-01",
        )
        db.add(order)
        db.flush()
        event = PaymentEvent(
            event_id="evt_123",
            event_type="payment_link.paid",
            order_id=order.id,
            payload={"event": "payment_link.paid"},
        )
        db.add(event)
        db.commit()

        stored = db.get(Order, order.id)
        assert stored is not None
        assert stored.org_id == 1
        assert stored.status == "pending"
        assert stored.currency == "INR"
        assert stored.provider == "razorpay"
        assert stored.contact.phone == "+919999999999"
        assert stored.course.id == course.id
        assert stored.batch.id == batch.id
        assert stored.enrollment.id == enrollment.id

        duplicate = PaymentEvent(
            event_id="evt_123",
            event_type="payment_link.paid",
            payload={},
        )
        db.add(duplicate)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    engine.dispose()
