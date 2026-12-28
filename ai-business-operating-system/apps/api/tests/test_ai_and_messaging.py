from fastapi.testclient import TestClient

from .conftest import csrf, register


def test_ai_returns_grounded_draft_without_provider(client: TestClient):
    register(client)
    response = client.post("/api/agents/customer_support/execute", json={"input": "What are your delivery dates?"}, headers=csrf(client))
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["provider_used"] is False
    assert result["requires_approval"] is True
    assert result["draft"]


def test_knowledge_upload_and_retrieval(client: TestClient):
    register(client)
    upload = client.post(
        "/api/knowledge/documents",
        files={"file": ("policy.txt", b"Our standard delivery time is 5 business days. Our refund window is 30 days.", "text/plain")},
        headers=csrf(client)
    )
    assert upload.status_code == 201, upload.text
    assert upload.json()["status"] == "ready"
    search = client.get("/api/knowledge/documents/search", params={"query": "refund window"})
    assert search.status_code == 200
    assert search.json()[0]["filename"] == "policy.txt"
    result = client.post("/api/agents/customer_support/execute", json={"input": "What is your refund policy?"}, headers=csrf(client))
    assert result.status_code == 200
    assert result.json()["sources"]


def test_website_inbox_draft_approval_and_automation(client: TestClient):
    register(client)
    business_id = client.get("/api/auth/me").json()["business"]["id"]
    received = client.post(f"/api/webhooks/website/{business_id}", json={"external_sender_id": "visitor-1", "customer_name": "Visitor", "body": "Hello"})
    assert received.status_code == 201, received.text
    conversations = client.get("/api/conversations")
    assert len(conversations.json()) == 1
    conversation_id = conversations.json()[0]["id"]
    automation = client.post(
        "/api/automations",
        json={"name": "Notify owner", "trigger_type": "message.received", "trigger_config": {}, "action_type": "notification.send", "action_config": {"title": "New message", "body": "A customer wrote in"}, "enabled": True},
        headers=csrf(client)
    )
    assert automation.status_code == 201
    received = client.post(f"/api/webhooks/website/{business_id}", json={"external_sender_id": "visitor-1", "customer_name": "Visitor", "body": "Need help"})
    assert received.status_code == 201
    runs = client.get("/api/automations/runs").json()
    assert runs[0]["status"] == "succeeded"
    drafted = client.post(f"/api/conversations/{conversation_id}/ai-reply", json={"body": "Need help", "agent_key": "customer_support"}, headers=csrf(client))
    assert drafted.status_code == 201, drafted.text
    message_id = drafted.json()["message"]["id"]
    approved = client.post(f"/api/conversations/{conversation_id}/messages/{message_id}/approve", headers=csrf(client))
    assert approved.status_code == 200
    assert approved.json()["status"] == "sent"
