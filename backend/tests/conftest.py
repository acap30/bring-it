import os
from collections.abc import Iterator
from pathlib import Path

# Integration tests run only when real DB credentials are exported in the shell.
REAL_DB_CONFIGURED = all(k in os.environ for k in ("DB_USER", "DB_PASSWORD"))
# Locally they are skipped without credentials; in CI that would pass silently, so fail instead.
if os.environ.get("CI") and not REAL_DB_CONFIGURED:
    raise RuntimeError("CI must run integration tests: export DB_USER and DB_PASSWORD")

# Tests only ever touch the test database, whatever DB_NAME is exported or in .env.
TEST_DB_NAME = os.environ.get("TEST_DB_NAME", "bringit_test")
if not TEST_DB_NAME.endswith("_test"):
    raise RuntimeError(f"TEST_DB_NAME must end in '_test', got {TEST_DB_NAME!r}")
os.environ["DB_NAME"] = TEST_DB_NAME
os.environ["ENVIRONMENT"] = "test"

# Tests must not depend on a developer's .env; provide dummy DB credentials.
# Unit/API tests swap the database for a fake instead of connecting.
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-that-is-long-enough-for-hs256")

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if REAL_DB_CONFIGURED:
        return
    skip = pytest.mark.skip(reason="export DB_USER and DB_PASSWORD to run")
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


@pytest.fixture(scope="session")
def migrated_db() -> None:
    """Bring the test database to the latest migration, once per run."""
    from alembic.config import Config

    from alembic import command

    command.upgrade(Config(str(Path(__file__).parents[1] / "alembic.ini")), "head")
