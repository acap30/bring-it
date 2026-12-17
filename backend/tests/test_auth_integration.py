"""Runs against the test database (TEST_DB_NAME), which is migrated to head first."""

import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.domain.errors import ConflictError
from app.domain.users import NewUser
from app.infrastructure.database.engine import get_engine
from app.infrastructure.database.models import UserModel
from app.infrastructure.database.repositories import SqlAlchemyUserRepository
from app.infrastructure.database.session import get_session_factory

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("migrated_db")]


@pytest.fixture
def username() -> Iterator[str]:
    """A unique username; the user (and its tokens, via cascade) is deleted afterwards."""
    name = f"it_{uuid.uuid4().hex[:12]}"
    yield name
    with get_session_factory()() as session:
        session.execute(delete(UserModel).where(UserModel.username == name))
        session.commit()
    get_engine().dispose()


def test_full_auth_flow(client: TestClient, username: str) -> None:
    password = "integration-pass-1"
    registered = client.post(
        "/auth/register",
        json={"username": username, "email": f"{username}@example.com", "password": password},
    )
    assert registered.status_code == 201

    login = client.post("/auth/login", json={"username": username.upper(), "password": password})
    assert login.status_code == 200
    first = login.json()

    refreshed = client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert refreshed.status_code == 200
    second = refreshed.json()

    me = client.get("/users/me", headers={"Authorization": f"Bearer {second['access_token']}"})
    assert me.status_code == 200 and me.json()["username"] == username

    # Replaying the rotated-out token kills the session, including the newest token.
    for token in (first["refresh_token"], second["refresh_token"]):
        assert client.post("/auth/refresh", json={"refresh_token": token}).status_code == 401


def test_duplicate_insert_differing_in_case_raises_conflict(username: str) -> None:
    """Covers the race where two registrations both pass the service's pre-check."""
    with get_session_factory()() as session:
        repo = SqlAlchemyUserRepository(session)
        repo.add(NewUser(username=username, email=f"{username}@example.com", password_hash="h"))

        with pytest.raises(ConflictError):
            repo.add(
                NewUser(username=username.upper(), email="other@example.com", password_hash="h")
            )

        # The savepoint kept the outer transaction usable.
        session.commit()
        assert _count(session, username) == 1


def _count(session: Session, username: str) -> int:
    return session.scalar(
        select(func.count()).select_from(UserModel).where(UserModel.username == username)
    )
