from app.refunds import create_refund_request

from .test_auth import auth


def make_request(db):
    ok, _ = create_refund_request(db, 1, 1, "arrived damaged")
    assert ok


def test_pending_list_shows_the_request(client, db):
    make_request(db)
    r = client.get("/admin/approvals", headers=auth(client, "admin@x.com"))
    assert r.status_code == 200
    [row] = r.json()
    assert row["order_id"] == 1 and row["reason"] == "arrived damaged" and row["decision"] == "pending"
    assert row["decided_by"] is None and row["decided_at"] is None


def test_approving_moves_it_to_history_with_the_admin_email(client, db):
    make_request(db)
    h = auth(client, "admin@x.com")
    r = client.post("/admin/approvals/1", json={"decision": "approved"}, headers=h)
    assert r.status_code == 200 and r.json()["decided_by"] == "admin@x.com"
    assert client.get("/admin/approvals", headers=h).json() == []
    [done] = client.get("/admin/approvals?status=approved", headers=h).json()
    assert done["decided_by"] == "admin@x.com"
    assert done["decided_at"].endswith("Z")


def test_rejecting_shows_up_under_rejected(client, db):
    make_request(db)
    h = auth(client, "admin@x.com")
    client.post("/admin/approvals/1", json={"decision": "rejected"}, headers=h)
    assert len(client.get("/admin/approvals?status=rejected", headers=h).json()) == 1


def test_deciding_twice_gives_409(client, db):
    make_request(db)
    h = auth(client, "admin@x.com")
    client.post("/admin/approvals/1", json={"decision": "approved"}, headers=h)
    assert client.post("/admin/approvals/1", json={"decision": "rejected"}, headers=h).status_code == 409


def test_unknown_approval_gives_404(client):
    r = client.post("/admin/approvals/999", json={"decision": "approved"}, headers=auth(client, "admin@x.com"))
    assert r.status_code == 404


def test_invalid_input_is_rejected(client):
    h = auth(client, "admin@x.com")
    assert client.post("/admin/approvals/1", json={"decision": "maybe"}, headers=h).status_code == 422
    assert client.get("/admin/approvals?status=bogus", headers=h).status_code == 422


def test_customer_cannot_decide(client, db):
    make_request(db)
    r = client.post("/admin/approvals/1", json={"decision": "approved"}, headers=auth(client, "a@x.com"))
    assert r.status_code == 403
