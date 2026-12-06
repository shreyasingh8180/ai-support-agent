from .conftest import PASSWORD


def login(client, email, password=PASSWORD):
    return client.post("/auth/login", data={"username": email, "password": password})


def auth(client, email):
    return {"Authorization": f"Bearer {login(client, email).json()['access_token']}"}


def test_login_success(client):
    r = login(client, "a@x.com")
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"


def test_wrong_password_and_unknown_user_look_the_same(client):
    bad_pw = login(client, "a@x.com", "nope")
    no_user = login(client, "ghost@x.com")
    assert bad_pw.status_code == no_user.status_code == 401
    assert bad_pw.json() == no_user.json()


def test_no_token_is_rejected(client):
    assert client.get("/orders/1").status_code == 401


def test_garbage_token_is_rejected(client):
    assert client.get("/orders/1", headers={"Authorization": "Bearer abc"}).status_code == 401


def test_customer_can_read_own_order(client):
    assert client.get("/orders/1", headers=auth(client, "a@x.com")).status_code == 200


def test_customer_cannot_read_other_customers_order(client):
    assert client.get("/orders/3", headers=auth(client, "a@x.com")).status_code == 404


def test_customer_cannot_list_other_customers_orders(client):
    assert client.get("/customers/2/orders", headers=auth(client, "a@x.com")).status_code == 403


def test_admin_can_read_any_order(client):
    assert client.get("/orders/3", headers=auth(client, "admin@x.com")).status_code == 200


def test_customer_cannot_use_admin_routes(client):
    assert client.get("/admin/approvals", headers=auth(client, "a@x.com")).status_code == 403


def test_admin_can_use_admin_routes(client):
    assert client.get("/admin/approvals", headers=auth(client, "admin@x.com")).status_code == 200
