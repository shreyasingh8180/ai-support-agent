import os
from fastapi.middleware.cors import CORSMiddleware
from .security import require_key

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from .database import get_db
from .models import Order, Customer

from .policy_routes import router as policy_router

app = FastAPI(title="Support Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_URL", "http://localhost:5173")],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(policy_router, dependencies=[Depends(require_key)])


@app.get("/health")
def health():
    return {"status": "ok"}


# No login yet: anyone can read any order. Add the ownership check before deploying real routes.
@app.get("/orders/{order_id}", dependencies=[Depends(require_key)])
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return {
        "id": order.id,
        "customer_id": order.customer_id,
        "item": order.item,
        "amount": float(order.amount),
        "status": order.status,
        "ordered_at": order.ordered_at.isoformat(),
    }

@app.get("/customers/{customer_id}/orders", dependencies=[Depends(require_key)])
def get_customer_orders(customer_id: int, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    orders = db.scalars(
        select(Order).where(Order.customer_id == customer_id)
        ).all()
    return [
        {
            "id": order.id,
            "customer_id": order.customer_id,
            "item": order.item,
            "amount": float(order.amount),
            "status": order.status,
            "ordered_at": order.ordered_at.isoformat(),
        }
        for order in orders
    ]