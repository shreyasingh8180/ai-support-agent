from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from .database import get_db
from .models import Order, Customer

from .policy_routes import router as policy_router

app = FastAPI(title="Support Agent API")

app.include_router(policy_router)


@app.get("/health")
def health():
    return {"status": "ok"}


# No login yet: anyone can read any order. Add the ownership check before deploying real routes.
@app.get("/orders/{order_id}")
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

@app.get("/customers/{customer_id}/orders")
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