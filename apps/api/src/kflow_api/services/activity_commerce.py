"""Small allowlisted commerce activity payloads; no provider bodies or payment links."""
from sqlalchemy.orm import Session
from kflow_db import Enrollment, Order
from kflow_api.services.activity import ActorRef, record_activity


def enrollment_created(db: Session, enrollment: Enrollment, actor: ActorRef | None = None) -> None:
    record_activity(db, type="enrollment.created", summary="Learner enrolled",
                    actor=actor, subject_type="enrollment", subject_id=enrollment.id,
                    meta={"contactId": enrollment.contact_id, "courseId": enrollment.course_id,
                          "batchId": enrollment.batch_id, "source": enrollment.source})


def order_activity(db: Session, order: Order, event_type: str,
                   actor: ActorRef | None = None) -> None:
    summaries = {
        "payment.paid": "Payment received",
        "order.created": "Payment order created",
        "order.cancelled": "Payment order cancelled",
        "order.swept": "Unpaid payment order expired",
    }
    record_activity(db, type=event_type,
                    summary=summaries.get(event_type, "Payment order updated"),
                    actor=actor, subject_type="order", subject_id=order.id,
                    meta={"contactId": order.contact_id, "courseId": order.course_id,
                          "enrollmentId": order.enrollment_id, "amount": order.amount,
                          "currency": order.currency, "paidAmountMinor": order.paid_amount_minor})
