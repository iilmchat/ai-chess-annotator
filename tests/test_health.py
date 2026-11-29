import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_health_returns_ok_or_degraded(client: TestClient) -> None:
    response = client.get("/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"ok", "degraded"}
    assert set(body["components"]) == {"db", "redis", "stockfish", "llm"}
    for comp in body["components"].values():
        assert comp["status"] in {"ok", "error", "skipped"}


def test_live_is_always_200(client: TestClient) -> None:
    response = client.get("/v1/live")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ready_returns_200_or_503_with_components(client: TestClient) -> None:
    response = client.get("/v1/ready")
    assert response.status_code in {200, 503}
    body = response.json()
    if response.status_code == 503:
        assert body["code"] == "not_ready"
        assert set(body["components"]) <= {"db", "redis", "stockfish"}
    else:
        assert body["status"] == "ok"