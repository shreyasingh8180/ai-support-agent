"""Create login accounts for the demo customers and one admin. Run: python -m app.seed_users"""
import os

from sqlalchemy import select

from .auth import hash_password
from .database import SessionLocal, engine
from .models import Customer, User

CUSTOMER_PASSWORD = "demo1234"  # fake data only


def seed_users():
    User.__table__.create(engine, checkfirst=True)
    admin_password = os.getenv("ADMIN_PASSWORD", "admin1234")
    with SessionLocal() as db:
        existing = set(db.scalars(select(User.email)))
        added = 0
        for c in db.scalars(select(Customer)):
            if c.email not in existing:
                db.add(User(email=c.email, password_hash=hash_password(CUSTOMER_PASSWORD),
                            role="customer", customer_id=c.id))
                added += 1
        if "admin@example.com" not in existing:
            db.add(User(email="admin@example.com", password_hash=hash_password(admin_password), role="admin"))
            added += 1
        db.commit()
    print(f"Added {added} users.")


if __name__ == "__main__":
    seed_users()
