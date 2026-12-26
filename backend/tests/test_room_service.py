from collections.abc import Iterator

import pytest

from app.application import room_service
from app.application.room_service import MAX_CODE_ATTEMPTS, RoomService, generate_room_code
from app.domain.errors import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)
from app.domain.rooms import ROOM_CODE_ALPHABET, ROOM_CODE_LENGTH
from app.domain.users import NewUser, User
from tests.fakes import FakeUnitOfWork


@pytest.fixture
def uow() -> FakeUnitOfWork:
    return FakeUnitOfWork()


@pytest.fixture
def rooms(uow: FakeUnitOfWork) -> RoomService:
    return RoomService(uow)


@pytest.fixture
def ana(uow: FakeUnitOfWork) -> User:
    return uow.users.add(NewUser("Ana", "ana@example.com", "h"))


@pytest.fixture
def bob(uow: FakeUnitOfWork) -> User:
    return uow.users.add(NewUser("Bob", "bob@example.com", "h"))


def _use_codes(monkeypatch: pytest.MonkeyPatch, *codes: str) -> Iterator[str]:
    remaining = iter(codes)
    monkeypatch.setattr(room_service, "generate_room_code", lambda: next(remaining))
    return remaining


def test_creator_is_host_and_only_player(
    rooms: RoomService, uow: FakeUnitOfWork, ana: User
) -> None:
    room = rooms.create_room(ana, "  Friday game ")

    assert room.name == "Friday game"
    assert room.max_players == 4
    assert room.host_id == ana.id
    assert [(p.user_id, p.display_name, p.is_host) for p in room.players] == [(ana.id, "Ana", True)]
    assert uow.commits == 1


@pytest.mark.parametrize("name", ["", "   ", "x" * 51])
def test_create_rejects_invalid_name(
    rooms: RoomService, uow: FakeUnitOfWork, ana: User, name: str
) -> None:
    with pytest.raises(ValidationError):
        rooms.create_room(ana, name)

    assert uow.rooms.rooms == {}


def test_generated_code_uses_the_room_alphabet() -> None:
    code = generate_room_code()

    assert len(code) == ROOM_CODE_LENGTH
    assert set(code) <= set(ROOM_CODE_ALPHABET)


def test_create_retries_when_code_is_taken(
    rooms: RoomService, ana: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    _use_codes(monkeypatch, "AAAAAA", "AAAAAA", "BBBBBB")

    assert rooms.create_room(ana, "one").code == "AAAAAA"
    assert rooms.create_room(ana, "two").code == "BBBBBB"


def test_create_gives_up_after_max_attempts(
    rooms: RoomService, uow: FakeUnitOfWork, ana: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    remaining = _use_codes(monkeypatch, *["AAAAAA"] * (1 + MAX_CODE_ATTEMPTS), "BBBBBB")
    rooms.create_room(ana, "one")

    with pytest.raises(ConflictError):
        rooms.create_room(ana, "two")

    assert next(remaining) == "BBBBBB"
    assert uow.commits == 1


def test_get_room_is_for_members_only(rooms: RoomService, ana: User, bob: User) -> None:
    room = rooms.create_room(ana, "Friday game")

    assert rooms.get_room(ana, room.code.lower()) == room
    with pytest.raises(PermissionDeniedError):
        rooms.get_room(bob, room.code)


def test_get_unknown_room(rooms: RoomService, ana: User) -> None:
    with pytest.raises(NotFoundError):
        rooms.get_room(ana, "NOSUCH")
