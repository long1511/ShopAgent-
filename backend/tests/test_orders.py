from app.models import Product
from tests.conftest import auth, make_user


def order(client, user, items):
    return client.post("/api/orders", json={"items": items}, headers=auth(user))


def test_place_order_snapshots_price_and_decrements_stock(client, db, customer, catalog):
    iphone = catalog["iphone"]
    r = order(client, customer, [{"product_id": iphone.id, "quantity": 2}, {"product_id": iphone.id, "quantity": 1}])
    assert r.status_code == 201
    body = r.json()
    assert body["total"] == 3 * 19_990_000
    assert body["items"][0]["quantity"] == 3  # duplicate lines merged
    db.refresh(iphone)
    assert iphone.stock == 2

    iphone.price = 1
    db.commit()
    again = client.get(f"/api/orders/{body['code']}", headers=auth(customer)).json()
    assert again["items"][0]["unit_price"] == 19_990_000


def test_out_of_stock_rolls_back_everything(client, db, customer, catalog):
    r = order(client, customer, [{"product_id": catalog["redmi"].id, "quantity": 1}, {"product_id": catalog["macbook"].id, "quantity": 2}])
    assert r.status_code == 422
    assert "Không đủ hàng" in r.json()["detail"]
    assert db.get(Product, catalog["redmi"].id).stock == 10  # first line was not kept


def test_inactive_product_cannot_be_ordered(client, customer, catalog):
    assert order(client, customer, [{"product_id": catalog["old"].id, "quantity": 1}]).status_code == 422


def test_customers_only_see_their_own_orders(client, db, customer, catalog):
    code = order(client, customer, [{"product_id": catalog["redmi"].id, "quantity": 1}]).json()["code"]
    other = make_user(db, "binh@test.dev")
    assert client.get(f"/api/orders/{code}", headers=auth(other)).status_code == 404
    assert client.get("/api/orders", headers=auth(other)).json() == []


def test_cancel_restocks(client, db, customer, catalog):
    code = order(client, customer, [{"product_id": catalog["redmi"].id, "quantity": 4}]).json()["code"]
    r = client.post(f"/api/orders/{code}/cancel", headers=auth(customer))
    assert r.json()["status"] == "cancelled"
    assert db.get(Product, catalog["redmi"].id).stock == 10
    assert client.post(f"/api/orders/{code}/cancel", headers=auth(customer)).status_code == 422


def test_status_workflow(client, admin, customer, catalog):
    code = order(client, customer, [{"product_id": catalog["redmi"].id, "quantity": 1}]).json()["code"]
    url = f"/api/admin/orders/{code}/status"
    assert client.patch(url, json={"status": "shipped"}, headers=auth(admin)).status_code == 422
    assert client.patch(url, json={"status": "paid"}, headers=auth(admin)).json()["status"] == "paid"
    assert client.post(f"/api/orders/{code}/cancel", headers=auth(customer)).status_code == 422
    assert client.patch(url, json={"status": "shipped"}, headers=auth(admin)).json()["status"] == "shipped"
    assert client.patch(url, json={"status": "cancelled"}, headers=auth(admin)).status_code == 422
    assert client.patch(url, json={"status": "paid"}, headers=auth(customer)).status_code == 403
