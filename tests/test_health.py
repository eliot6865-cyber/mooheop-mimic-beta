from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_reports_api_but_not_game_readiness() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "api_ready"
    assert response.json()["game_status"] == "not_playable"


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
