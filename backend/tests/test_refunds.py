from app.models import Refund
from app.refunds import create_refund_request, decide
import pytest


def test_delivered_order_creates_pending_refund(db):
    ok, _ = create_refund_request(db, 1, 1, "arrived damaged")
    assert ok
    assert db.query(Refund).one().status == "pending"


def test_other_customers_order_is_refused(db):
    ok, _ = create_refund_request(db, 1, 3, "arrived damaged")
    assert not ok and db.query(Refund).count() == 0


def test_undelivered_order_is_refused(db):
    ok, _ = create_refund_request(db, 1, 2, "changed my mind")
    assert not ok


def test_duplicate_request_is_refused(db):
    create_refund_request(db, 1, 1, "arrived damaged")
    ok, _ = create_refund_request(db, 1, 1, "arrived damaged")
    assert not ok and db.query(Refund).count() == 1


def test_decision_can_only_be_made_once(db):
    create_refund_request(db, 1, 1, "arrived damaged")
    assert decide(db, 1, "approved", "admin").decision == "approved"
    with pytest.raises(ValueError):
        decide(db, 1, "rejected", "admin")
    assert db.query(Refund).one().status == "approved"
