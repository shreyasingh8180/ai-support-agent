"""Create the tables and add made-up data. Run: python -m app.seed"""
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from .database import Base, SessionLocal, engine
from .models import Customer, Order

NAMES = ["Asha", "Ravi", "Meera", "Arjun", "Priya", "Kabir", "Neha", "Vikram", "Sara", "Dev"]
ITEMS = ["Headphones", "Keyboard", "Mouse", "Monitor", "Webcam", "Desk Lamp"]
STATUSES = ["processing", "shipped", "delivered", "delivered", "cancelled"]


def seed():
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(Customer).limit(1)):
            print("Data already exists, nothing added.")
            return

        customers = [Customer(name=n, email=f"{n.lower()}@example.com") for n in NAMES]
        db.add_all(customers)
        db.flush()  # gives each customer an id

        for i in range(30):
            db.add(Order(
                customer_id=customers[i % 10].id,
                item=ITEMS[i % len(ITEMS)],
                amount=Decimal(499 + (i % 7) * 350),
                status=STATUSES[i % len(STATUSES)],
                ordered_at=datetime.now() - timedelta(days=i * 2),
            ))
        db.commit()
        print("Added 10 customers and 30 orders.")


if __name__ == "__main__":
    seed()
