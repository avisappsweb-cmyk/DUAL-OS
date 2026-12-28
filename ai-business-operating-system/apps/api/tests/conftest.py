import os
from pathlib import Path

os.environ["APP_ENV"] = "test"
os.environ["APP_SECRET_KEY"] = "test-secret-key-with-sufficient-entropy"
os.environ["DATABASE_URL"] = f"sqlite:////tmp/aibios-tests-{os.getpid()}.db"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["RATE_LIMIT_STORAGE_URI"] = "memory://"
os.environ["STORAGE_DIR"] = f"/tmp/aibios-test-storage-{os.getpid()}"
os.environ["AI_PROVIDER"] = "none"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app
from app.rate_limit import limiter


@pytest.fixture(autouse=True)
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    limiter.reset()
    Path(os.environ["STORAGE_DIR"]).mkdir(parents=True, exist_ok=True)
    with TestClient(app) as test_client:
        yield test_client
    Base.metadata.drop_all(bind=engine)


def register(client: TestClient, email: str = "owner@example.com", business: str = "Acme") -> dict:
    response = client.post("/api/auth/register", json={"name": "Owner", "email": email, "password": "secure-password-123", "business_name": business})
    assert response.status_code == 200, response.text
    return response.json()


def csrf(client: TestClient) -> dict:
    return {"X-CSRF-Token": client.cookies.get("aibios_csrf", "")}
