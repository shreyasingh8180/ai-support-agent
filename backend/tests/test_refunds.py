from datetime import timedelta

import pytest

from app.models import Order, Refund
from app.refunds import create_refund_request, decide, order_summary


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


def after_delivery(db, days, seconds=0):
    return db.get(Order, 1).delivered_at + timedelta(days=days, seconds=seconds)


def test_damaged_refund_is_allowed_on_day_7_but_not_after(db):
    ok, _ = create_refund_request(db, 1, 1, "broken", "damaged", now=after_delivery(db, 7))
    assert ok


def test_damaged_refund_is_refused_after_7_days(db):
    ok, message = create_refund_request(db, 1, 1, "broken", "damaged", now=after_delivery(db, 7, 1))
    assert not ok and "window has closed" in message and db.query(Refund).count() == 0


def test_unused_return_has_a_longer_window(db):
    late = after_delivery(db, 10)
    assert not create_refund_request(db, 1, 1, "broken", "damaged", now=late)[0]
    assert create_refund_request(db, 1, 1, "not needed", "unused_return", now=late)[0]


def test_unused_return_is_refused_after_15_days(db):
    ok, _ = create_refund_request(db, 1, 1, "not needed", "unused_return", now=after_delivery(db, 16))
    assert not ok


def test_missing_delivery_date_is_refused(db):
    db.get(Order, 1).delivered_at = None
    db.commit()
    ok, message = create_refund_request(db, 1, 1, "broken")
    assert not ok and "no delivery date" in message


def test_unknown_reason_type_is_refused(db):
    assert not create_refund_request(db, 1, 1, "broken", "because")[0]


def test_order_summary_gives_dates_and_window_state(db):
    order = db.get(Order, 1)
    assert "delivered on" in order_summary(order) and "damaged-item refunds open until" in order_summary(order)
    assert "damaged-item refunds closed on" in order_summary(order, now=after_delivery(db, 8))
