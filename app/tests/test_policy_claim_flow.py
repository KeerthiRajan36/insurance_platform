import io

from app.tests.conftest import auth_header


def _setup_plan_customer(client, headers):
    plan = client.post("/api/v1/plans", headers=headers, json={
        "plan_name": "Family Health Shield", "plan_type": "Health", "coverage_amount": 500000,
        "premium_amount": 12000, "duration_years": 1, "eligibility_age_min": 18, "eligibility_age_max": 65
    }).json()

    customer = client.post("/api/v1/customers", headers=headers, json={
        "full_name": "Ravi Kumar", "email": "ravi@example.com", "phone": "9876543210",
        "date_of_birth": "1994-05-15", "address": "Chennai, TN", "identification_number": "ID-1001"
    }).json()
    return plan, customer


def test_full_policy_and_claim_lifecycle(client):
    headers = auth_header(client)
    plan, customer = _setup_plan_customer(client, headers)

    # Create policy -> starts Pending
    policy = client.post("/api/v1/policies", headers=headers, json={
        "customer_id": customer["id"], "plan_id": plan["id"], "start_date": "2026-01-01"
    }).json()
    assert policy["policy_status"] == "Pending"

    # Claims blocked on a pending policy
    r = client.post("/api/v1/claims", headers=headers, json={
        "policy_id": policy["id"], "claim_type": "Health", "incident_date": "2026-02-01",
        "claim_amount": 1000, "description": "too early"
    })
    assert r.status_code == 400

    # A failed payment must not activate the policy
    client.post(f"/api/v1/policies/{policy['id']}/premium-payment", headers=headers, json={
        "amount": 12000, "payment_method": "UPI", "transaction_id": "TXN-FAIL", "payment_status": "Failed"
    })
    still_pending = client.get(f"/api/v1/policies/{policy['id']}", headers=headers).json()
    assert still_pending["policy_status"] == "Pending"

    # A successful payment activates it
    pay = client.post(f"/api/v1/policies/{policy['id']}/premium-payment", headers=headers, json={
        "amount": 12000, "payment_method": "UPI", "transaction_id": "TXN-OK"
    })
    assert pay.status_code == 201
    active = client.get(f"/api/v1/policies/{policy['id']}", headers=headers).json()
    assert active["policy_status"] == "Active"

    # Wrong-amount payment rejected
    r = client.post(f"/api/v1/policies/{policy['id']}/premium-payment", headers=headers, json={
        "amount": 1, "payment_method": "Card", "transaction_id": "TXN-BAD-AMT"
    })
    assert r.status_code == 400

    # Now create a claim
    claim = client.post("/api/v1/claims", headers=headers, json={
        "policy_id": policy["id"], "claim_type": "Health", "incident_date": "2026-02-15",
        "claim_amount": 45000, "description": "Surgery"
    }).json()
    assert claim["status"] == "Submitted"

    # Duplicate claim for same incident rejected
    r = client.post("/api/v1/claims", headers=headers, json={
        "policy_id": policy["id"], "claim_type": "Health", "incident_date": "2026-02-15",
        "claim_amount": 45000, "description": "duplicate"
    })
    assert r.status_code == 409

    # Submit for review
    r = client.post(f"/api/v1/claims/{claim['id']}/submit", headers=headers)
    assert r.json()["status"] == "Under Review"

    # Cannot approve without a verified document + assessment
    assert client.post(f"/api/v1/claims/{claim['id']}/approve", headers=headers).status_code == 400

    # Upload and verify a document
    doc = client.post(
        f"/api/v1/claims/{claim['id']}/documents",
        headers=headers,
        data={"document_type": "Medical Report"},
        files={"file": ("report.pdf", io.BytesIO(b"dummy pdf content"), "application/pdf")},
    ).json()
    assert doc["verification_status"] == "Pending"

    assert client.post(f"/api/v1/claims/{claim['id']}/approve", headers=headers).status_code == 400  # still unverified

    client.put(f"/api/v1/documents/{doc['id']}/verify", headers=headers, json={"verification_status": "Verified"})

    assert client.post(f"/api/v1/claims/{claim['id']}/approve", headers=headers).status_code == 400  # no assessment yet

    # Create assessment (capped by claim amount / coverage)
    assessment = client.post(f"/api/v1/claims/{claim['id']}/assessment", headers=headers, json={
        "eligible_amount": 40000, "recommendation": "Partial Approve", "assessment_notes": "Deductible applied"
    }).json()
    assert assessment["eligible_amount"] == 40000

    # Approve
    approved = client.post(f"/api/v1/claims/{claim['id']}/approve", headers=headers).json()
    assert approved["status"] == "Approved"

    # Settlement cannot exceed eligible amount
    assert client.post(f"/api/v1/claims/{claim['id']}/settle", headers=headers, json={"approved_amount": 45000}).status_code == 400

    # Settle within eligible amount
    settlement = client.post(f"/api/v1/claims/{claim['id']}/settle", headers=headers, json={"approved_amount": 40000}).json()
    assert settlement["settlement_status"] == "Completed"

    final_claim = client.get(f"/api/v1/claims/{claim['id']}", headers=headers).json()
    assert final_claim["status"] == "Settled"

    # Dashboard reflects it
    summary = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert summary["total_settlement_amount"] == 40000
    assert summary["active_policies"] == 1


def test_beneficiary_percentage_cannot_exceed_100(client):
    headers = auth_header(client)
    plan, customer = _setup_plan_customer(client, headers)
    policy = client.post("/api/v1/policies", headers=headers, json={
        "customer_id": customer["id"], "plan_id": plan["id"], "start_date": "2026-01-01"
    }).json()

    r1 = client.post(f"/api/v1/policies/{policy['id']}/beneficiaries", headers=headers, json={
        "name": "Spouse", "relationship_type": "Spouse", "percentage": 70
    })
    assert r1.status_code == 201

    r2 = client.post(f"/api/v1/policies/{policy['id']}/beneficiaries", headers=headers, json={
        "name": "Child", "relationship_type": "Son", "percentage": 40
    })
    assert r2.status_code == 400


def test_claim_amount_cannot_exceed_coverage(client):
    headers = auth_header(client)
    plan, customer = _setup_plan_customer(client, headers)
    policy = client.post("/api/v1/policies", headers=headers, json={
        "customer_id": customer["id"], "plan_id": plan["id"], "start_date": "2026-01-01"
    }).json()
    client.post(f"/api/v1/policies/{policy['id']}/premium-payment", headers=headers, json={
        "amount": 12000, "payment_method": "UPI", "transaction_id": "TXN-COV"
    })

    r = client.post("/api/v1/claims", headers=headers, json={
        "policy_id": policy["id"], "claim_type": "Health", "incident_date": "2026-02-01",
        "claim_amount": 999999999, "description": "too big"
    })
    assert r.status_code == 400
