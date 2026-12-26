"""Runs against the test database (TEST_DB_NAME), which is migrated to head first."""

import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.application.room_service import generate_room_code
from app.domain.errors import ConflictError
from app.domain.rooms import NewRoom
from app.domain.users import NewUser, User
from app.infrastructure.database.engine import get_engine
from app.infrastructure.database.models import RoomModel, RoomPlayerModel, UserModel
from app.infrastructure.database.repositories import (
    SqlAlchemyRoomRepository,
    SqlAlchemyUserRepository,
)
from app.infrastructure.database.session import get_session_factory
from app.infrastructure.security import Argon2PasswordHasher

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("migrated_db")]

PASSWORD = "integration-pass-1"


@pytest.fixture
def host() -> Iterator[User]:
    """A stored user; the user and the rooms it hosts are deleted afterwards."""
    name = f"it_{uuid.uuid4().hex[:12]}"
    with get_session_factory()() as session:
        user = SqlAlchemyUserRepository(session).add(
            NewUser(name, f"{name}@example.com", Argon2PasswordHasher().hash(PASSWORD))
        )
        session.commit()
    yield user
    with get_session_factory()() as session:
        hosted = select(RoomModel.id).where(RoomModel.host_id == user.id)
        session.execute(delete(RoomPlayerModel).where(RoomPlayerModel.room_id.in_(hosted)))
        session.execute(delete(RoomModel).where(RoomModel.host_id == user.id))
        session.execute(delete(UserModel).where(UserModel.id == user.id))
        session.commit()
    get_engine().dispose()


def test_create_and_read_room(client: TestClient, host: User) -> None:
    login = client.post("/auth/login", json={"username": host.username, "password": PASSWORD})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    created = client.post("/rooms", json={"name": "Soba žurka 🎉"}, headers=headers)

    assert created.status_code == 201
    room = created.json()
    assert room["name"] == "Soba žurka 🎉"
    assert room["players"] == [
        {"user_id": host.id, "display_name": host.username, "is_host": True}
    ]
    read = client.get(f"/rooms/{room['code']}", headers=headers)
    assert read.status_code == 200
    assert read.json() == room


def test_duplicate_code_raises_conflict_and_keeps_transaction_usable(host: User) -> None:
    code, other_code = generate_room_code(), generate_room_code()
    with get_session_factory()() as session:
        repo = SqlAlchemyRoomRepository(session)
        repo.add(NewRoom(code, "one", host.id, host.username))

        with pytest.raises(ConflictError):
            repo.add(NewRoom(code, "two", host.id, host.username))

        repo.add(NewRoom(other_code, "three", host.id, host.username))
        session.commit()

    with get_session_factory()() as session:
        repo = SqlAlchemyRoomRepository(session)
        first, third = repo.get_by_code(code), repo.get_by_code(other_code)
        assert first is not None and first.name == "one"
        assert third is not None and third.name == "three"
        # The failed attempt left no player row behind.
        player_rows = session.scalar(
            select(func.count())
            .select_from(RoomPlayerModel)
            .where(RoomPlayerModel.user_id == host.id)
        )
        assert player_rows == 2


def test_inactive_players_are_not_listed(host: User) -> None:
    code = generate_room_code()
    with get_session_factory()() as session:
        repo = SqlAlchemyRoomRepository(session)
        room = repo.add(NewRoom(code, "one", host.id, host.username))
        player = session.scalars(
            select(RoomPlayerModel).where(RoomPlayerModel.room_id == room.id)
        ).one()
        player.is_active = False
        session.commit()

        found = repo.get_by_code(code)
        assert found is not None and found.players == ()
