"""Re-date the demo orders relative to today so refund windows stay meaningful.

Run: python -m app.refresh_demo           (re-date orders)
     python -m app.refresh_demo --reset   (also clear refunds, approvals and chat history)
"""
import sys
from datetime import timedelta

from sqlalchemy import delete, select

from .database import SessionLocal
from .models import Approval, Message, Order, Refund
from .refunds import utc_now

# Days since delivery for the 1st, 2nd, 3rd... delivered order (by id). A mix of
# inside the 7-day window, between 7 and 15 days, and past both.
DELIVERED_DAYS_AGO = [2, 3, 5, 20, 4, 9, 1, 12, 6, 2, 3, 30]


def refresh(reset: bool = False) -> None:
    now = utc_now()
    with SessionLocal() as db:
        if reset:
            db.execute(delete(Approval))
            db.execute(delete(Refund))
            db.execute(delete(Message))

        delivered = 0
        for order in db.scalars(select(Order).order_by(Order.id)):
            if order.status == "delivered":
                days = DELIVERED_DAYS_AGO[delivered % len(DELIVERED_DAYS_AGO)]
                delivered += 1
                order.delivered_at = now - timedelta(days=days)
                order.ordered_at = order.delivered_at - timedelta(days=4)
            else:
                order.delivered_at = None
                order.ordered_at = now - timedelta(days=1 + order.id % 5)
        db.commit()
    print(f"Re-dated orders ({delivered} delivered)" + (" and cleared refunds, approvals and messages." if reset else "."))


if __name__ == "__main__":
    refresh(reset="--reset" in sys.argv)
