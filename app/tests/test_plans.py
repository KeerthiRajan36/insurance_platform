from app.tests.conftest import auth_header


def test_create_plan_success(client):
    headers = auth_header(client)
    r = client.post("/api/v1/plans", headers=headers, json={
        "plan_name": "Term Life", "plan_type": "Life", "coverage_amount": 1000000, "premium_amount": 8000,
        "duration_years": 5, "eligibility_age_min": 21, "eligibility_age_max": 55
    })
    assert r.status_code == 201
    assert r.json()["plan_name"] == "Term Life"


def test_coverage_must_exceed_premium(client):
    headers = auth_header(client)
    r = client.post("/api/v1/plans", headers=headers, json={
        "plan_name": "Bad Plan", "plan_type": "Life", "coverage_amount": 1000, "premium_amount": 5000,
        "duration_years": 1, "eligibility_age_min": 18, "eligibility_age_max": 60
    })
    assert r.status_code == 422


def test_non_admin_cannot_create_plan(client):
    client.post("/api/v1/auth/register", json={
        "full_name": "Agent Bob", "email": "agent@example.com", "password": "AgentPass123", "role": "agent"
    })
    login = client.post("/api/v1/auth/login", json={"email": "agent@example.com", "password": "AgentPass123"})
    token = login.json()["access_token"]

    r = client.post("/api/v1/plans", headers={"Authorization": f"Bearer {token}"}, json={
        "plan_name": "Sneaky Plan", "plan_type": "Life", "coverage_amount": 100000, "premium_amount": 1000,
        "duration_years": 1, "eligibility_age_min": 18, "eligibility_age_max": 60
    })
    assert r.status_code == 403
