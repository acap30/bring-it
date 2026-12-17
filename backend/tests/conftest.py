import os
from collections.abc import Iterator

# Integration tests run only when real DB credentials are exported in the shell.
REAL_DB_CONFIGURED = all(k in os.environ for k in ("DB_USER", "DB_PASSWORD", "DB_NAME"))

# Tests must not depend on a developer's .env; provide dummy DB credentials.
# Tests that need the database override dependencies instead of connecting.
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("DB_NAME", "bringit_test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-that-is-long-enough-for-hs256")

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if REAL_DB_CONFIGURED:
        return
    skip = pytest.mark.skip(reason="export DB_USER, DB_PASSWORD and DB_NAME to run")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def app() -> FastAPI:
    return create_app()


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
