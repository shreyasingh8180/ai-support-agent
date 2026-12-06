import os

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from .admin_routes import router as admin_router
from .auth import get_current_user, require_admin
from .auth_routes import router as auth_router
from .chat_routes import router as chat_router
from .database import get_db
from .models import Customer, Order, User
from .policy_routes import router as policy_router

app = FastAPI(title="Support Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_URL", "http://localhost:5173")],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(policy_router, dependencies=[Depends(get_current_user)])
app.include_router(admin_router, dependencies=[Depends(require_admin)])


@app.get("/health")
def health():
    return {"status": "ok"}


def _order_json(o: Order) -> dict:
    return {
        "id": o.id,
        "customer_id": o.customer_id,
        "item": o.item,
        "amount": float(o.amount),
        "status": o.status,
        "ordered_at": o.ordered_at.isoformat(),
    }


@app.get("/orders/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    order = db.get(Order, order_id)
    # Someone else's order gets the same 404 as a missing one, so IDs can't be probed.
    if order is None or (user.role != "admin" and order.customer_id != user.customer_id):
        raise HTTPException(status_code=404, detail="Order not found")
    return _order_json(order)


@app.get("/customers/{customer_id}/orders")
def get_customer_orders(
    customer_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    if user.role != "admin" and user.customer_id != customer_id:
        raise HTTPException(status_code=403, detail="Not allowed")
    if db.get(Customer, customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    orders = db.scalars(select(Order).where(Order.customer_id == customer_id).order_by(Order.id)).all()
    return [_order_json(o) for o in orders]
