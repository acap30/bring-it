"""Runs against the test database (TEST_DB_NAME), which is migrated to head first."""

import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.exc import DatabaseError
from sqlalchemy.orm import Session

from app.application.room_service import generate_room_code
from app.domain.errors import ConflictError
from app.domain.rooms import NewRoom, Room
from app.domain.users import NewGuest, NewUser
from app.infrastructure.database.engine import get_engine
from app.infrastructure.database.models import RoomModel, RoomPlayerModel, UserModel
from app.infrastructure.database.repositories import (
    SqlAlchemyRoomRepository,
    SqlAlchemyUserRepository,
)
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


@pytest.fixture
def room(username: str) -> Iterator[Room]:
    """A room hosted by the `username` user; it and its guests are deleted afterwards."""
    with get_session_factory()() as session:
        host = SqlAlchemyUserRepository(session).add(
            NewUser(username, f"{username}@example.com", "h")
        )
        stored = SqlAlchemyRoomRepository(session).add(
            NewRoom(generate_room_code(), "room", host.id, host.username)
        )
        session.commit()
    yield stored
    with get_session_factory()() as session:
        session.execute(delete(UserModel).where(UserModel.guest_room_id == stored.id))
        session.execute(delete(RoomPlayerModel).where(RoomPlayerModel.room_id == stored.id))
        session.execute(delete(RoomModel).where(RoomModel.id == stored.id))
        session.commit()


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


def test_guest_is_stored_with_its_room_and_cannot_log_in(client: TestClient, room: Room) -> None:
    name = f"guest_{uuid.uuid4().hex[:12]}"
    with get_session_factory()() as session:
        added = SqlAlchemyUserRepository(session).add_guest(NewGuest(name, room.id))
        session.commit()

    with get_session_factory()() as session:
        guest = SqlAlchemyUserRepository(session).get_by_id(added.id)
    assert guest == added
    assert guest.is_guest and guest.email is None and guest.password_hash is None
    assert (guest.guest_room_id, guest.guest_room_code) == (room.id, room.code)

    login = client.post("/auth/login", json={"username": name, "password": "any-password-1"})
    assert login.status_code == 401


def test_database_rejects_rows_mixing_guest_and_registered_fields(room: Room) -> None:
    name = f"bad_{uuid.uuid4().hex[:12]}"
    credentials = {"email": f"{name}@example.com", "password_hash": "h"}
    invalid = [
        {"is_guest": True},  # no room
        {"is_guest": True, "guest_room_id": room.id, **credentials},
        {"is_guest": False},  # no credentials
        {"is_guest": False, "guest_room_id": room.id, **credentials},
    ]
    for fields in invalid:
        with get_session_factory()() as session:
            session.add(UserModel(username=name, **fields))
            with pytest.raises(DatabaseError, match="ck_users_guest_fields"):
                session.flush()


def _count(session: Session, username: str) -> int:
    return session.scalar(
        select(func.count()).select_from(UserModel).where(UserModel.username == username)
    )
