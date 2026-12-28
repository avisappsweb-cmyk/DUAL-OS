from sqlalchemy import select

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.models import Integration
from .conftest import csrf, register


def test_credentials_are_encrypted_and_not_exposed(client: TestClient):
    register(client)
    response = client.put(
        "/api/integrations/telegram",
        json={"name": "Telegram", "provider": "telegram_bot", "config": {"webhook_secret": "secret"}, "credentials": {"bot_token": "test-bot-token"}},
        headers=csrf(client)
    )
    assert response.status_code == 200, response.text
    assert "credentials_encrypted" not in response.json()
    assert "bot_token" not in response.text
    db = SessionLocal()
    integration = db.scalar(select(Integration).where(Integration.key == "telegram"))
    assert "test-bot-token" not in str(integration.credentials_encrypted)
    db.close()
    catalog = client.get("/api/integrations").json()
    telegram = next(item for item in catalog if item["key"] == "telegram")
    assert "bot_token" not in str(telegram)


def test_voice_requires_consent_and_configured_provider(client: TestClient):
    register(client)
    customer = client.post("/api/customers", json={"name": "Call Customer", "phone": "+15551234567"}, headers=csrf(client)).json()
    call_payload = {"customer_id": customer["id"], "phone": "+15551234567", "consent_verified": False}
    denied = client.post("/api/calls", json=call_payload, headers=csrf(client))
    assert denied.status_code == 403
    consent = client.post(
        f"/api/customers/{customer['id']}/consents",
        json={"channel": "phone", "purpose": "voice_call", "granted": True},
        headers=csrf(client)
    )
    assert consent.status_code == 201
    call = client.post("/api/calls", json={**call_payload, "consent_verified": True}, headers=csrf(client))
    assert call.status_code == 201, call.text
    started = client.post(f"/api/calls/{call.json()['id']}/start", headers=csrf(client))
    assert started.status_code == 502
    assert "provider" in started.json()["detail"].lower()


def test_emergency_stop_blocks_ai(client: TestClient):
    register(client)
    stopped = client.post("/api/business/emergency-stop", headers=csrf(client))
    assert stopped.status_code == 200
    response = client.post("/api/agents/customer_support/execute", json={"input": "Hello"}, headers=csrf(client))
    assert response.status_code == 403
