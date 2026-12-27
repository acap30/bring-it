"""Runs against the test database (TEST_DB_NAME), which is migrated to head first."""

import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update

from app.api.dependencies import get_auth_service
from app.application.guest_service import GuestService
from app.application.room_service import RoomService, generate_room_code
from app.domain.errors import ConflictError
from app.domain.rooms import NewRoom, Room, RoomPlayer, RoomStatus
from app.domain.users import NewUser, User
from app.infrastructure.database.engine import get_engine
from app.infrastructure.database.models import (
    RefreshTokenModel,
    RoomModel,
    RoomPlayerModel,
    UserModel,
)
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
        # A guest who is host can't be deleted while the room points to it.
        session.execute(
            update(RoomModel).where(RoomModel.id.in_(room_ids)).values(host_id=ids[0])
        )
        session.execute(delete(UserModel).where(UserModel.guest_room_id.in_(room_ids)))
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
        {
            "user_id": host.id,
            "username": host.username,
            "display_name": host.username,
            "is_guest": False,
            "is_host": True,
        }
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


def _guest_rows(code: str) -> tuple[int, int, int]:
    """Stored guests of the room, their player rows and their refresh tokens."""
    with get_session_factory()() as session:
        guest_ids = session.scalars(
            select(UserModel.id)
            .join(RoomModel, RoomModel.id == UserModel.guest_room_id)
            .where(RoomModel.code == code)
        ).all()
        players, tokens = (
            session.scalar(
                select(func.count()).select_from(model).where(model.user_id.in_(guest_ids))
            )
            for model in (RoomPlayerModel, RefreshTokenModel)
        )
        return len(guest_ids), players, tokens


def test_guest_join_flow(client: TestClient, host: User) -> None:
    code = _create_room(host)

    joined = client.post(f"/rooms/{code}/join-as-guest", json={"display_name": "Marko"})

    assert joined.status_code == 201
    assert _guest_rows(code) == (1, 1, 1)
    refreshed = client.post(
        "/auth/refresh", json={"refresh_token": joined.json()["refresh_token"]}
    )
    assert refreshed.status_code == 200
    headers = {"Authorization": f"Bearer {refreshed.json()['access_token']}"}
    read = client.get(f"/rooms/{code}", headers=headers)
    assert read.status_code == 200
    player = read.json()["players"][-1]
    assert player["username"].startswith("guest_")
    assert (player["display_name"], player["is_guest"], player["is_host"]) == ("Marko", True, False)


def test_failed_guest_join_stores_no_rows(client: TestClient, users: list[User]) -> None:
    full, ended = _create_room(users[0]), _create_room(users[0])
    for user in users[1:4]:
        _join(user, full)
    _leave(users[0], ended)

    for code in (full, ended):
        response = client.post(f"/rooms/{code}/join-as-guest", json={"display_name": "Marko"})
        assert response.status_code == 409
        assert _guest_rows(code) == (0, 0, 0)


def test_simultaneous_guest_joins_fill_only_the_last_place(users: list[User]) -> None:
    code = _create_room(users[0])
    _join(users[1], code)
    _join(users[2], code)  # one free place left
    barrier = Barrier(3)

    def try_to_join(_: int) -> bool:
        with get_session_factory()() as session:
            uow = SqlAlchemyUnitOfWork(session)
            guests = GuestService(uow, get_auth_service(uow))
            barrier.wait(timeout=10)
            try:
                guests.join_room(code, "Marko")
            except ConflictError:
                return False
            return True

    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(try_to_join, range(3)))

    assert results.count(True) == 1
    assert len(_active_players(code)) == 4
    assert _guest_rows(code) == (1, 1, 1)


def test_guest_becomes_host_last_and_rejoins_as_the_same_player(users: list[User]) -> None:
    host, second = users[:2]
    code = _create_room(host)
    with get_session_factory()() as session:
        uow = SqlAlchemyUnitOfWork(session)
        auth = get_auth_service(uow)
        pair = GuestService(uow, auth).join_room(code, "Marko")
        guest = auth.user_from_access_token(pair.access_token)
    _join(second, code)

    def hosts() -> list[int]:
        return [player.user_id for player in _active_players(code) if player.is_host]

    _leave(host, code)
    assert hosts() == [second.id]  # although the guest joined earlier
    _leave(second, code)
    assert hosts() == [guest.id]
    _join(second, code)
    _leave(guest, code)
    assert hosts() == [second.id]

    rejoined = _join(guest, code)

    assert rejoined.host_id == second.id
    player = next(p for p in rejoined.players if p.user_id == guest.id)
    assert (player.display_name, player.is_guest, player.is_host) == ("Marko", True, False)
    assert _guest_rows(code) == (1, 1, 1)


def test_ending_a_room_locks_out_its_guests_but_keeps_their_rows(
    client: TestClient, host: User
) -> None:
    ending, other = _create_room(host), _create_room(host)
    pair, other_pair = (
        client.post(f"/rooms/{code}/join-as-guest", json={"display_name": "Marko"}).json()
        for code in (ending, other)
    )
    guest = {"Authorization": f"Bearer {pair['access_token']}"}
    _leave(host, ending)

    assert client.post(f"/rooms/{ending}/leave", headers=guest).status_code == 204

    assert client.get("/users/me", headers=guest).status_code == 401
    refresh = client.post("/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert refresh.status_code == 401
    assert _guest_rows(ending) == (1, 1, 1)
    with get_session_factory()() as session:
        rows = session.execute(
            select(RoomModel.code, RoomPlayerModel.display_name, RefreshTokenModel.revoked_at)
            .join(UserModel, UserModel.guest_room_id == RoomModel.id)
            .join(RoomPlayerModel, RoomPlayerModel.user_id == UserModel.id)
            .join(RefreshTokenModel, RefreshTokenModel.user_id == UserModel.id)
            .where(RoomModel.code.in_([ending, other]))
        ).all()
    assert {code: (name, revoked is not None) for code, name, revoked in rows} == {
        ending: ("Marko", True),
        other: ("Marko", False),
    }
    still_valid = client.post(
        "/auth/refresh", json={"refresh_token": other_pair["refresh_token"]}
    )
    assert still_valid.status_code == 200
