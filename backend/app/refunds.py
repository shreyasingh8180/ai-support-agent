from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Approval, Order, Refund

OPEN_STATUSES = ("pending", "approved")
SUPPORT_CONTACT = "support@example.com"  # placeholder for the demo

# Reason type -> (label, days after delivery). This is the single source of truth for the windows.
WINDOWS = {
    "damaged": ("damaged-item", 7),
    "unused_return": ("unused-return", 15),
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)  # the database stores naive UTC


def _day(dt: datetime) -> str:
    return f"{dt:%d %b %Y}"


def order_summary(order: Order, now: datetime | None = None) -> str:
    """What the agent is told about an order. Dates and window maths are done here, not by the model."""
    now = now or utc_now()
    text = (
        f"Order {order.id}: {order.item}, amount {order.amount}, status {order.status}, "
        f"ordered on {_day(order.ordered_at)}"
    )
    if order.status == "delivered":
        if order.delivered_at is None:
            return text + ". Delivery date is not on record."
        text += f", delivered on {_day(order.delivered_at)} ({(now - order.delivered_at).days} days ago)"
        parts = []
        for label, days in WINDOWS.values():
            deadline = order.delivered_at + timedelta(days=days)
            state = f"open until {_day(deadline)}" if now <= deadline else f"closed on {_day(deadline)}"
            parts.append(f"{label} refunds {state}")
        text += ". Refund windows: " + "; ".join(parts)
    return text


def create_refund_request(
    db: Session,
    customer_id: int,
    order_id: int,
    reason: str,
    reason_type: str = "damaged",
    now: datetime | None = None,
) -> tuple[bool, str]:
    """Rules live in code, not in the prompt. Returns (created, message for the agent)."""
    now = now or utc_now()
    reason = reason.strip()
    if not reason:
        return False, "A reason is required."
    if reason_type not in WINDOWS:
        return False, f"Unknown reason type. Use one of: {', '.join(WINDOWS)}."

    order = db.get(Order, order_id)
    if order is None or order.customer_id != customer_id:
        return False, "Order not found for this customer."
    if order.status != "delivered":
        return False, f"Only delivered orders can be refunded. This order is {order.status}."

    existing = db.scalar(
        select(Refund).where(Refund.order_id == order_id, Refund.status.in_(OPEN_STATUSES))
    )
    if existing:
        return False, f"Refund request {existing.id} already exists for this order ({existing.status})."

    if order.delivered_at is None:
        return False, f"This order has no delivery date on record, so it cannot be checked. Contact {SUPPORT_CONTACT}."
    label, days = WINDOWS[reason_type]
    if now > order.delivered_at + timedelta(days=days):
        return False, (
            f"The refund window has closed: {label} refunds must be requested within {days} days of delivery, "
            f"and this order was delivered on {_day(order.delivered_at)}. "
            f"The customer can contact {SUPPORT_CONTACT}."
        )

    refund = Refund(order_id=order_id, amount=order.amount, reason=reason[:500], status="pending")
    db.add(refund)
    db.flush()  # gives the refund an id
    db.add(Approval(refund_id=refund.id, decision="pending"))
    db.commit()
    return True, (
        f"Refund request {refund.id} for {order.amount} was submitted. "
        "It is NOT approved yet: a support team member must review it."
    )


def decide(db: Session, approval_id: int, decision: str, decided_by: str) -> Approval | None:
    """Returns None if the approval does not exist; raises ValueError if already decided."""
    approval = db.scalar(select(Approval).where(Approval.id == approval_id).with_for_update())
    if approval is None:
        return None
    if approval.decision != "pending":
        raise ValueError(f"Already {approval.decision}")

    approval.decision = decision
    approval.decided_by = decided_by
    approval.decided_at = utc_now()
    refund = db.get(Refund, approval.refund_id)
    refund.status = decision  # "approved" or "rejected"
    db.commit()
    return approval
