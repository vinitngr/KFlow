"""Advisory refund checks. A score never authorizes payment."""
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class RefundCheck:
    code: str
    passed: bool
    detail: str


def refund_checks(*, now: datetime, paid_at: datetime | None, progress: int | None,
                  amount: int | None, paid: bool, identity_verified: bool,
                  proof_verified: bool, window_days: int, progress_limit: int,
                  high_value: int, require_proof: bool) -> list[RefundCheck]:
    return [
        RefundCheck("identity", identity_verified, "A reviewer must verify the claimant owns this purchase."),
        RefundCheck("payment", paid, "A paid order must be matched to the refund phone."),
        RefundCheck("window", paid_at is not None and paid_at <= now <= paid_at + timedelta(days=window_days),
                    f"Within {window_days} days of payment; missing dates require review."),
        RefundCheck("progress", progress is not None and progress <= progress_limit,
                    f"Recorded course progress at or below {progress_limit}%; unknown requires review."),
        RefundCheck("amount", amount is not None and 0 < amount < high_value,
                    f"Amounts at or above ₹{high_value} require a policy exception."),
        RefundCheck("proof", proof_verified or not require_proof,
                    "Payment proof must be checked by a reviewer when required."),
    ]


def allowed_transition(status: str, action: str) -> bool:
    return action in {
        "AI_TRIAGE": {"verify", "approve", "reject", "review"},
        "MANUAL_REVIEW": {"verify", "approve", "reject"},
        "IN_PROCESS": {"settle", "review"},
        "DECLINED": {"review"},
        "COMPLETED": set(),
    }.get(status, set())
