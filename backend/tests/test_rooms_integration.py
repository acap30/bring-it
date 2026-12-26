"""Runs against the test database (TEST_DB_NAME), which is migrated to head first."""

import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.application.room_service import RoomService, generate_room_code
from app.domain.errors import ConflictError
from app.domain.rooms import NewRoom, Room, RoomPlayer, RoomStatus
from app.domain.users import NewUser, User
from app.infrastructure.database.engine import get_engine
from app.infrastructure.database.models import RoomModel, RoomPlayerModel, UserModel
from app.infrastructure.database.repositories import (
    SqlAlchemyRoomRepository,
    SqlAlchemyUserRepository,
)
from app.infrastructure.database.session import get_session_factory
from app.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from app.infrastructure.security import Argon2PasswordHasher

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("migrated_db")]

PASSWORD = "integration-pass-1"


@pytest.fixture
def users() -> Iterator[list[User]]:
    """Six stored users; they and the rooms they created or joined are deleted afterwards."""
    password_hash = Argon2PasswordHasher().hash(PASSWORD)
    names = [f"it_{uuid.uuid4().hex[:12]}" for _ in range(6)]
    with get_session_factory()() as session:
        repo = SqlAlchemyUserRepository(session)
        stored = [repo.add(NewUser(n, f"{n}@example.com", password_hash)) for n in names]
        session.commit()
    yield stored
    ids = [user.id for user in stored]
    with get_session_factory()() as session:
        room_ids = session.scalars(
            select(RoomPlayerModel.room_id).where(RoomPlayerModel.user_id.in_(ids)).distinct()
        ).all()
        session.execute(delete(RoomPlayerModel).where(RoomPlayerModel.room_id.in_(room_ids)))
        session.execute(delete(RoomModel).where(RoomModel.id.in_(room_ids)))
        session.execute(delete(UserModel).where(UserModel.id.in_(ids)))
        session.commit()
    get_engine().dispose()


@pytest.fixture
def host(users: list[User]) -> User:
    return users[0]


def _create_room(host: User) -> str:
    with get_session_factory()() as session:
        return RoomService(SqlAlchemyUnitOfWork(session)).create_room(host, "room").code


def _join(user: User, code: str) -> Room:
    with get_session_factory()() as session:
        return RoomService(SqlAlchemyUnitOfWork(session)).join_room(user, code)


def _leave(user: User, code: str) -> None:
    with get_session_factory()() as session:
        RoomService(SqlAlchemyUnitOfWork(session)).leave_room(user, code)


def _active_players(code: str) -> tuple[RoomPlayer, ...]:
    with get_session_factory()() as session:
        room = SqlAlchemyRoomRepository(session).get_by_code(code)
        assert room is not None
        return room.players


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


def test_simultaneous_joins_cannot_exceed_capacity(users: list[User]) -> None:
    host, second, *rivals = users
    code = _create_room(host)
    _join(second, code)
    _join(rivals.pop(), code)  # one free place left
    barrier = Barrier(len(rivals))

    def try_to_join(user: User) -> bool:
        with get_session_factory()() as session:
            uow = SqlAlchemyUnitOfWork(session)
            uow.users.get_by_id(user.id)  # like the login check, before the room is locked
            barrier.wait(timeout=10)
            try:
                RoomService(uow).join_room(user, code)
            except ConflictError:
                return False
            return True

    with ThreadPoolExecutor(len(rivals)) as pool:
        results = list(pool.map(try_to_join, rivals))

    assert results.count(True) == 1
    assert len(_active_players(code)) == 4


def test_join_counts_players_committed_after_the_login_check(users: list[User]) -> None:
    """Needs READ COMMITTED: with a snapshot from the login check, the room looks free."""
    host, second, third, fourth, late, _ = users
    code = _create_room(host)
    _join(second, code)
    _join(third, code)
    with get_session_factory()() as session:
        uow = SqlAlchemyUnitOfWork(session)
        uow.users.get_by_id(late.id)
        _join(fourth, code)

        with pytest.raises(ConflictError, match="full"):
            RoomService(uow).join_room(late, code)

    assert len(_active_players(code)) == 4


def test_leave_transfers_host_and_rejoin_reuses_the_row(users: list[User]) -> None:
    host, second = users[:2]
    code = _create_room(host)
    _join(second, code)

    _leave(host, code)
    assert [(p.user_id, p.is_host) for p in _active_players(code)] == [(second.id, True)]

    rejoined = _join(host, code)
    assert rejoined.host_id == second.id
    assert {p.user_id: p.is_host for p in rejoined.players} == {host.id: False, second.id: True}
    with get_session_factory()() as session:
        rows = session.scalar(
            select(func.count())
            .select_from(RoomPlayerModel)
            .where(RoomPlayerModel.room_id == rejoined.id)
        )
    assert rows == 2


def test_room_ends_when_everyone_has_left(host: User) -> None:
    code = _create_room(host)

    _leave(host, code)

    with get_session_factory()() as session:
        room = SqlAlchemyRoomRepository(session).get_by_code(code)
    assert room is not None
    assert room.status is RoomStatus.ENDED
    assert room.players == ()
    with pytest.raises(ConflictError, match="no longer available"):
        _join(host, code)
