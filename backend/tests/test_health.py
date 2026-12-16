from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes.health import database_available


def test_health_ok_when_database_reachable(app: FastAPI, client: TestClient) -> None:
    app.dependency_overrides[database_available] = lambda: True

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_503_when_database_unreachable(app: FastAPI, client: TestClient) -> None:
    app.dependency_overrides[database_available] = lambda: False

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"
