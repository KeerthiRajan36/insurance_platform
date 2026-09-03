def test_register_and_login(client):
    r = client.post("/api/v1/auth/register", json={
        "full_name": "Jane Doe", "email": "jane@example.com", "password": "SecurePass123", "role": "customer"
    })
    assert r.status_code == 201
    assert r.json()["email"] == "jane@example.com"

    r = client.post("/api/v1/auth/login", json={"email": "jane@example.com", "password": "SecurePass123"})
    assert r.status_code == 200
    body = r.json()
    assert "access_token" in body and "refresh_token" in body


def test_duplicate_registration_rejected(client):
    payload = {"full_name": "Jane Doe", "email": "dup@example.com", "password": "SecurePass123"}
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    assert client.post("/api/v1/auth/register", json=payload).status_code == 409


def test_wrong_password_rejected(client):
    client.post("/api/v1/auth/register", json={
        "full_name": "Jane Doe", "email": "jane2@example.com", "password": "SecurePass123"
    })
    r = client.post("/api/v1/auth/login", json={"email": "jane2@example.com", "password": "WrongPassword"})
    assert r.status_code == 401


def test_refresh_token_rotates_and_revokes_old(client):
    from app.tests.conftest import auth_header

    client.post("/api/v1/auth/register", json={
        "full_name": "Admin", "email": "admin2@example.com", "password": "AdminPass123", "role": "super_admin"
    })
    login = client.post("/api/v1/auth/login", json={"email": "admin2@example.com", "password": "AdminPass123"})
    refresh_token = login.json()["refresh_token"]

    r1 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert r1.status_code == 200

    # The old refresh token must now be revoked (single-use / rotation).
    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert r2.status_code == 401


def test_protected_route_requires_token(client):
    r = client.get("/api/v1/customers")
    assert r.status_code == 401
