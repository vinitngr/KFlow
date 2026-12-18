"""Framework-free demo admission policy."""


def demo_admission_status(*, capacity: int, reserved: int, auto_approve: bool,
                          waitlist_when_full: bool) -> str:
    if capacity > 0 and reserved >= capacity:
        return "waitlisted" if waitlist_when_full else "full"
    return "approved" if auto_approve else "pending"


def demo_allowance_exhausted(attended: int, maximum: int) -> bool:
    return maximum > 0 and attended >= maximum
