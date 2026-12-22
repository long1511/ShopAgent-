from tests.conftest import auth


def test_list_hides_inactive_and_paginates(client, catalog):
    r = client.get("/api/products", params={"size": 2})
    body = r.json()
    assert body["total"] == 3
    assert len(body["items"]) == 2
    assert "PH-OLD" not in [p["sku"] for p in body["items"]]


def test_filters_and_sort(client, catalog):
    r = client.get("/api/products", params={"q": "phone", "sort": "price_asc"})
    assert [p["sku"] for p in r.json()["items"]] == ["PH-IP15"]
    r = client.get("/api/products", params={"max_price": 20_000_000, "sort": "price_desc"})
    assert [p["sku"] for p in r.json()["items"]] == ["PH-IP15", "PH-RN13"]
    r = client.get("/api/products", params={"category_id": catalog["macbook"].category_id})
    assert [p["sku"] for p in r.json()["items"]] == ["LT-MBA"]


def test_inactive_product_is_404(client, catalog):
    assert client.get(f"/api/products/{catalog['old'].id}").status_code == 404


def test_admin_crud(client, admin, catalog):
    cat_id = catalog["iphone"].category_id
    data = {"sku": "PH-NEW", "name": "Phone mới", "price": 1000, "stock": 2, "category_id": cat_id}
    r = client.post("/api/admin/products", json=data, headers=auth(admin))
    assert r.status_code == 201
    product_id = r.json()["id"]
    assert client.post("/api/admin/products", json=data, headers=auth(admin)).status_code == 409

    r = client.patch(f"/api/admin/products/{product_id}", json={"price": 2000}, headers=auth(admin))
    assert r.json()["price"] == 2000

    assert client.delete(f"/api/admin/products/{product_id}", headers=auth(admin)).status_code == 204
    assert client.get(f"/api/products/{product_id}").status_code == 404


def test_validation(client, admin, catalog):
    bad = {"sku": "bad sku", "name": "", "price": -1, "stock": 0, "category_id": 999}
    assert client.post("/api/admin/products", json=bad, headers=auth(admin)).status_code == 422
    unknown_category = {"sku": "PH-X1", "name": "X", "price": 1, "stock": 0, "category_id": 999}
    r = client.post("/api/admin/products", json=unknown_category, headers=auth(admin))
    assert r.status_code == 422
    assert "Danh mục" in r.json()["detail"]
