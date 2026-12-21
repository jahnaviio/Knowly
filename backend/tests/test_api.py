"""Focused FastAPI route tests using mocked local application services."""

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_query_validation_rejects_empty_question(client):
    response = client.post("/api/query", json={"question": "", "mode": "hybrid", "top_k": 5})
    assert response.status_code == 422


def test_system_status_is_structured(client):
    response = client.get("/api/system/status")
    assert response.status_code == 200
    body = response.json()
    assert "indexed_documents" in body
    assert "embedding_model" in body


def test_conversation_api_round_trip(client):
    created = client.post("/api/conversations", json={"title": "Benefits question"})
    assert created.status_code == 200
    conversation = created.json()

    renamed = client.patch(f"/api/conversations/{conversation['id']}", json={"title": "Employee benefits"})
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Employee benefits"

    deleted = client.delete(f"/api/conversations/{conversation['id']}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
