import os

# Set BEFORE importing app code, so tests never touch the real database.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET"] = "test-secret-not-for-production-use-only-1234"

from datetime import timedelta  # noqa: E402
from decimal import Decimal  # noqa: E402

import bcrypt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app import main  # noqa: E402,F401  (registers every table)
from app.refunds import utc_now  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.models import Customer, Order, User  # noqa: E402

PASSWORD = "demo1234"


@pytest.fixture()
def engine():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    # policy_chunks uses a Postgres-only vector column, so SQLite skips it.
    tables = [t for t in Base.metadata.sorted_tables if t.name != "policy_chunks"]
    Base.metadata.create_all(eng, tables=tables)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine):
    with Session(engine) as session:
        session.add_all([Customer(id=1, name="A", email="a@x.com"), Customer(id=2, name="B", email="b@x.com")])
        for oid, cid, status in [(1, 1, "delivered"), (2, 1, "shipped"), (3, 2, "delivered")]:
            delivered_at = utc_now() - timedelta(days=2) if status == "delivered" else None
            session.add(Order(id=oid, customer_id=cid, item="Mouse", amount=Decimal("500"),
                              status=status, ordered_at=utc_now() - timedelta(days=6),
                              delivered_at=delivered_at))
        pw = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt(rounds=4)).decode()  # low cost = fast tests
        session.add_all([
            User(email="a@x.com", password_hash=pw, role="customer", customer_id=1),
            User(email="b@x.com", password_hash=pw, role="customer", customer_id=2),
            User(email="admin@x.com", password_hash=pw, role="admin"),
        ])
        session.commit()
        yield session


@pytest.fixture()
def client(engine, db):
    def override():
        with Session(engine) as s:
            yield s

    main.app.dependency_overrides[get_db] = override
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()
