from __future__ import annotations

import os
import uuid
from typing import Any


class WriteChecks:
    def check_payment_status(
        self, phone: str, course_id: str | None = None, order_id: str | None = None,
    ) -> None:
        payload: dict[str, str] = {"phone": phone}
        if order_id:
            payload["orderId"] = order_id
        elif course_id:
            payload["courseId"] = course_id
        body = self.expect_json(
            "POST", "/api/tools/check_payment_status",
            payload,
            extra_headers={"X-Phone-Number": phone},
        )
        self.require(body.get("ok") is True and body.get("tool") == "check_payment_status",
                     "payment status response shape is invalid")
        order = body.get("order")
        if order is not None:
            self.require(
                all(key in order for key in ("orderId", "status", "amount", "currency", "paid")),
                "payment status omitted order attributes",
            )
            self.require(order["paid"] == (order["status"] == "paid"),
                         "payment status paid flag contradicts order status")

    def check_refund_status(self, phone: str) -> None:
        body = self.expect_json(
            "POST", "/api/tools/refund_status", {"phone": phone},
            extra_headers={"X-Phone-Number": phone},
        )
        self.require(body.get("ok") is True and isinstance(body.get("result"), str),
                     "refund status response shape is invalid")
        self.require(phone not in body["result"],
                     "refund status exposed the learner's phone")

    def run_waitlist_write(self, phone: str) -> None:
        marker = uuid.uuid4().hex[:12]
        phone_headers = {"X-Phone-Number": phone}

        topic = f"ZQX{marker}UnlistedTopic"
        first = self.expect_json(
            "POST", "/api/tools/waitlist",
            {"topic": topic, "phone": phone, "preferredMode": "Online",
             "level": "Beginner", "budgetMin": 1, "budgetMax": 2,
             "notes": f"Disposable integration test {marker}", "interestLevel": "warm"},
            extra_headers=phone_headers,
        )
        second = self.expect_json(
            "POST", "/api/tools/waitlist",
            {"topic": topic, "phone": phone, "interestLevel": "high"},
            extra_headers=phone_headers,
        )
        self.require(first.get("action") in {"created", "updated"},
                     "waitlist did not create/update a demand")
        self.require(first.get("demandId") and second.get("demandId") == first["demandId"],
                     "repeat waitlist call did not reuse the demand")
        self.require(second.get("askCount", 0) > first.get("askCount", 0),
                     "repeat waitlist call did not increment askCount")

    def run_refund_write(self, phone: str) -> None:
        marker = uuid.uuid4().hex[:12]
        phone_headers = {"X-Phone-Number": phone}
        refund_key = f"live-refund-{marker}"
        refund = self.expect_json(
            "POST", "/api/tools/create_refund_request",
            {"phone": phone, "courseTitle": f"Integration test {marker}",
             "reasonCode": "other", "reason": f"Integration test only {marker}",
             "idempotencyKey": refund_key},
            extra_headers=phone_headers,
        )
        self.require(refund.get("ok") is True and "Refund " in refund.get("result", ""),
                     "refund request response is invalid")
        status = self.expect_json(
            "POST", "/api/tools/refund_status", {"phone": phone},
            extra_headers=phone_headers,
        )
        self.require(status.get("ok") is True and isinstance(status.get("result"), str),
                     "refund status response shape is invalid")
        self.require(refund_key not in status.get("result", "") or
                     refund["result"].split(":", 1)[0].replace("Refund ", "") in status["result"],
                     "refund status does not include the new request")

    def run_write_tools(self, phone: str) -> None:
        self.run_waitlist_write(phone)
        self.run_refund_write(phone)

    def run_payment_writes(
        self, phone: str, course_id: str, email: str, name: str,
        batch_id: str | None = None,
    ) -> None:
        self.require(bool(email), "KFLOW_TEST_EMAIL is required for enrollment tests")
        marker = uuid.uuid4().hex[:12]
        phone_headers = {"X-Phone-Number": phone}
        enroll_payload = {
            "name": name, "phone": phone, "email": email, "courseId": course_id,
            "idempotencyKey": f"live-enroll-{marker}",
        }
        batch_id = batch_id or os.getenv("KFLOW_TEST_BATCH_ID", "").strip()
        if batch_id:
            enroll_payload["batchId"] = batch_id
        enrolled = self.expect_json(
            "POST", "/api/tools/enroll_learner", enroll_payload,
            extra_headers=phone_headers,
        )
        self.require(enrolled.get("ok") is True and enrolled.get("orderId"),
                     "enrollment did not return an order")
        created_order = self.expect_json(
            "POST", "/api/tools/create_order",
            {"phone": phone, "courseId": course_id, "idempotencyKey": f"live-order-{marker}"},
            extra_headers=phone_headers,
        )
        self.require(created_order.get("ok") is True and created_order.get("orderId"),
                     "create_order response is invalid")
        pay_status = self.expect_json(
            "POST", "/api/tools/check_payment_status",
            {"phone": phone, "orderId": created_order["orderId"]},
            extra_headers=phone_headers,
        )
        self.require(pay_status.get("ok") is True and pay_status.get("order") is not None,
                     "payment status did not find the new order")
        regenerated = self.expect_json(
            "POST", "/api/tools/regenerate_payment_link",
            {"phone": phone, "orderId": created_order["orderId"]},
            extra_headers=phone_headers,
        )
        self.require(regenerated.get("ok") is True and regenerated.get("orderId"),
                     "regenerate payment link response is invalid")
