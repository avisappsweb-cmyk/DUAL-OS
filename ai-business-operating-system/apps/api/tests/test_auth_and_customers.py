from fastapi.testclient import TestClient

from app.main import app
from .conftest import csrf, register


def test_registration_and_agent_inventory(client: TestClient):
    payload = register(client)
    assert payload["business"]["name"] == "Acme"
    assert payload["user"]["email"] == "owner@example.com"
    assert "password_hash" not in payload["user"]
    agents = client.get("/api/agents")
    assert agents.status_code == 200
    assert len(agents.json()) == 9
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["membership"]["role"] == "owner"


def test_customer_crud_requires_csrf_and_scopes_records(client: TestClient):
    register(client)
    payload = {"name": "Ada Lovelace", "email": "ada@example.com", "status": "new_lead", "tags": ["vip"]}
    denied = client.post("/api/customers", json=payload)
    assert denied.status_code == 403
    created = client.post("/api/customers", json=payload, headers=csrf(client))
    assert created.status_code == 201, created.text
    customer_id = created.json()["id"]
    updated = client.patch(f"/api/customers/{customer_id}", json={"status": "interested"}, headers=csrf(client))
    assert updated.status_code == 200
    assert updated.json()["status"] == "interested"
    customers = client.get("/api/customers")
    assert len(customers.json()) == 1
    detail = client.get(f"/api/customers/{customer_id}")
    assert detail.status_code == 200
    assert detail.json()["customer"]["name"] == "Ada Lovelace"


def test_business_tenancy_is_isolated(client: TestClient):
    register(client)
    client.post("/api/customers", json={"name": "Acme Customer"}, headers=csrf(client))
    with TestClient(app) as other:
        register(other, email="other@example.com", business="Other Business")
        assert other.get("/api/customers").json() == []
