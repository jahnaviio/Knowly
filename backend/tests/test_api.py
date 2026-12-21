"""Focused FastAPI route tests using isolated temporary storage."""

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import app
from backend.app.persistence import AppPersistence
from backend.app.services import AppServices


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        data_dir=tmp_path / "data",
        storage_dir=tmp_path / "storage",
        data_raw=tmp_path / "data" / "raw",
        data_processed=tmp_path / "data" / "processed",
        data_evaluation=tmp_path / "data" / "evaluation",
    )
    with TestClient(app) as test_client:
        app.state.settings = settings
        app.state.services = AppServices(settings)
        app.state.persistence = AppPersistence(settings.storage_dir / "knowly.db")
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

    blank_rename = client.patch(f"/api/conversations/{conversation['id']}", json={"title": "   "})
    assert blank_rename.status_code == 422

    deleted = client.delete(f"/api/conversations/{conversation['id']}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_ollama_health_endpoint_structured(client):
    response = client.get("/api/ollama/health")
    assert response.status_code == 200
    body = response.json()
    assert "reachable" in body
    assert "model_available" in body
