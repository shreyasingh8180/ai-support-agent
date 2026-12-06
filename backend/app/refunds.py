from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Approval, Order, Refund

OPEN_STATUSES = ("pending", "approved")


def create_refund_request(db: Session, customer_id: int, order_id: int, reason: str) -> tuple[bool, str]:
    """Rules live in code, not in the prompt. Returns (created, message for the agent)."""
    reason = reason.strip()
    if not reason:
        return False, "A reason is required."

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
    approval.decided_at = datetime.now()
    refund = db.get(Refund, approval.refund_id)
    refund.status = decision  # "approved" or "rejected"
    db.commit()
    return approval
