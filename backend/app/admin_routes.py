from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import require_admin
from .database import get_db
from .models import Approval, Customer, Order, Refund, User
from .refunds import decide

router = APIRouter(prefix="/admin")


class Decision(BaseModel):
    decision: Literal["approved", "rejected"]


@router.get("/approvals")
def list_approvals(status: str = "pending", db: Session = Depends(get_db)):
    query = (
        select(Approval, Refund, Order, Customer)
        .join(Refund, Approval.refund_id == Refund.id)
        .join(Order, Refund.order_id == Order.id)
        .join(Customer, Order.customer_id == Customer.id)
        .where(Approval.decision == status)
        .order_by(Approval.id)
    )
    return [
        {
            "approval_id": a.id,
            "refund_id": r.id,
            "customer": c.name,
            "order_id": o.id,
            "item": o.item,
            "amount": float(r.amount),
            "reason": r.reason,
            "decision": a.decision,
        }
        for a, r, o, c in db.execute(query).all()
    ]


@router.post("/approvals/{approval_id}")
def decide_approval(
    approval_id: int, body: Decision, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    try:
        approval = decide(db, approval_id, body.decision, admin.email)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    if approval is None:
        raise HTTPException(status_code=404, detail="Approval not found")
    return {"approval_id": approval.id, "decision": approval.decision}
