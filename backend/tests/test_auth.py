from tests.conftest import auth


def test_register_login_and_me(client):
    r = client.post("/api/auth/register", json={"email": "Lan@Test.dev", "password": "secret123", "full_name": "Lan"})
    assert r.status_code == 201
    r = client.post("/api/auth/login", json={"email": "lan@test.dev", "password": "secret123"})
    assert r.status_code == 200
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.json()["email"] == "lan@test.dev"
    assert me.json()["role"] == "customer"


def test_register_cannot_choose_role(client):
    r = client.post("/api/auth/register", json={"email": "x@test.dev", "password": "secret123", "full_name": "X", "role": "admin"})
    token = r.json()["access_token"]
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["role"] == "customer"


def test_duplicate_email_rejected(client, customer):
    r = client.post("/api/auth/register", json={"email": customer.email, "password": "secret123", "full_name": "Dup"})
    assert r.status_code == 409


def test_login_errors_do_not_reveal_accounts(client, customer):
    wrong_password = client.post("/api/auth/login", json={"email": customer.email, "password": "nope-nope"})
    unknown_email = client.post("/api/auth/login", json={"email": "ghost@test.dev", "password": "nope-nope"})
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_invalid_or_missing_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401


def test_password_rules(client):
    short = client.post("/api/auth/register", json={"email": "s@test.dev", "password": "123", "full_name": "S"})
    assert short.status_code == 422


def test_admin_routes_need_admin(client, customer, catalog):
    r = client.patch(f"/api/admin/products/{catalog['iphone'].id}", json={"price": 1}, headers=auth(customer))
    assert r.status_code == 403
