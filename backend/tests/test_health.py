import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes.health import database_available
from app.core.config import get_settings
from app.infrastructure.database.engine import check_database_connection, get_engine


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


@pytest.mark.integration
def test_check_database_connection_against_live_database() -> None:
    # Both are cached; clear them so the engine is built from the exported credentials.
    get_settings.cache_clear()
    get_engine.cache_clear()
    try:
        assert check_database_connection() is True
    finally:
        get_engine().dispose()
        get_engine.cache_clear()
