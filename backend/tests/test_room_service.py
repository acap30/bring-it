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
from app.domain.rooms import ROOM_CODE_ALPHABET, ROOM_CODE_LENGTH, Room, RoomStatus
from app.domain.users import NewGuest, NewUser, User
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


# --- joining and leaving -----------------------------------------------------------


def _add_users(uow: FakeUnitOfWork, count: int) -> list[User]:
    return [
        uow.users.add(NewUser(f"user{i}", f"user{i}@example.com", "h")) for i in range(count)
    ]


def _players(room: Room) -> list[tuple[str, bool]]:
    return [(player.display_name, player.is_host) for player in room.players]


def test_join_adds_player_who_is_not_host(rooms: RoomService, ana: User, bob: User) -> None:
    code = rooms.create_room(ana, "Friday game").code

    joined = rooms.join_room(bob, code.lower())

    assert _players(joined) == [("Ana", True), ("Bob", False)]
    assert rooms.get_room(bob, code) == joined


def test_full_room_rejects_new_players_but_not_members(
    rooms: RoomService, uow: FakeUnitOfWork, ana: User
) -> None:
    code = rooms.create_room(ana, "Friday game").code
    *members, late = _add_users(uow, 4)
    for member in members:
        full = rooms.join_room(member, code)

    with pytest.raises(ConflictError, match="full"):
        rooms.join_room(late, code)

    assert rooms.join_room(members[0], code) == full  # joining again changes nothing
    rooms.leave_room(members[0], code)
    assert rooms.join_room(late, code).is_member(late.id)


def test_host_role_goes_to_earliest_player_and_is_not_given_back(
    rooms: RoomService, uow: FakeUnitOfWork, ana: User, bob: User
) -> None:
    code = rooms.create_room(ana, "Friday game").code
    (cid,) = _add_users(uow, 1)
    rooms.join_room(bob, code)
    rooms.join_room(cid, code)

    rooms.leave_room(ana, code)

    room = rooms.get_room(bob, code)
    assert _players(room) == [("Bob", True), ("user0", False)]
    assert room.host_id == bob.id
    assert _players(rooms.join_room(ana, code)) == [
        ("Bob", True),
        ("user0", False),
        ("Ana", False),
    ]


def test_host_stays_when_another_player_leaves(rooms: RoomService, ana: User, bob: User) -> None:
    code = rooms.create_room(ana, "Friday game").code
    rooms.join_room(bob, code)

    rooms.leave_room(bob, code)

    assert _players(rooms.get_room(ana, code)) == [("Ana", True)]


def test_room_ends_when_last_player_leaves(
    rooms: RoomService, uow: FakeUnitOfWork, ana: User, bob: User
) -> None:
    code = rooms.create_room(ana, "Friday game").code

    rooms.leave_room(ana, code)

    assert uow.rooms.rooms[code].status is RoomStatus.ENDED
    for user in (ana, bob):
        with pytest.raises(ConflictError, match="no longer available"):
            rooms.join_room(user, code)


def test_only_members_can_leave(rooms: RoomService, ana: User, bob: User) -> None:
    code = rooms.create_room(ana, "Friday game").code

    with pytest.raises(PermissionDeniedError):
        rooms.leave_room(bob, code)

    assert _players(rooms.get_room(ana, code)) == [("Ana", True)]


def test_join_and_leave_unknown_room(rooms: RoomService, ana: User) -> None:
    for action in (rooms.join_room, rooms.leave_room):
        with pytest.raises(NotFoundError):
            action(ana, "NOSUCH")


def test_rooms_are_independent(rooms: RoomService, ana: User, bob: User) -> None:
    first = rooms.create_room(ana, "one").code
    second = rooms.create_room(ana, "two").code
    rooms.join_room(bob, first)
    rooms.join_room(bob, second)

    rooms.leave_room(ana, first)

    assert _players(rooms.get_room(bob, first)) == [("Bob", True)]
    assert _players(rooms.get_room(bob, second)) == [("Ana", True), ("Bob", False)]


# --- guests ------------------------------------------------------------------------


def _add_guest(uow: FakeUnitOfWork, code: str, name: str) -> User:
    """A guest in the room, as GuestService creates it."""
    room = uow.rooms.rooms[code]
    guest = uow.users.add_guest(NewGuest(f"guest_{name}", room.id))
    uow.rooms.activate_player(room.id, guest.id, display_name=name)
    return guest


def test_guest_cannot_create_a_room(rooms: RoomService, uow: FakeUnitOfWork, ana: User) -> None:
    code = rooms.create_room(ana, "Friday game").code
    guest = _add_guest(uow, code, "Marko")

    with pytest.raises(PermissionDeniedError):
        rooms.create_room(guest, "my own")

    assert list(uow.rooms.rooms) == [code]


def test_guest_cannot_use_another_room(
    rooms: RoomService, uow: FakeUnitOfWork, ana: User
) -> None:
    guest = _add_guest(uow, rooms.create_room(ana, "own").code, "Marko")
    other, full, ended = (rooms.create_room(ana, name).code for name in ("a", "b", "c"))
    for user in _add_users(uow, 3):
        rooms.join_room(user, full)
    rooms.leave_room(ana, ended)
    before = dict(uow.rooms.rooms)

    for code in (other, full, ended):
        for action in (rooms.join_room, rooms.get_room, rooms.leave_room):
            with pytest.raises(PermissionDeniedError):
                action(guest, code)

    assert uow.rooms.rooms == before


def test_guest_rejoins_as_the_same_player_if_there_is_room(
    rooms: RoomService, uow: FakeUnitOfWork, ana: User
) -> None:
    code = rooms.create_room(ana, "Friday game").code
    guest = _add_guest(uow, code, "Marko")
    others = _add_users(uow, 3)

    rooms.leave_room(guest, code)
    for user in others:
        rooms.join_room(user, code)
    with pytest.raises(ConflictError, match="full"):
        rooms.join_room(guest, code)
    rooms.leave_room(others[0], code)

    player = rooms.join_room(guest, code).players[-1]
    assert (player.user_id, player.display_name, player.is_guest) == (guest.id, "Marko", True)


def test_host_role_goes_to_registered_users_before_guests(
    rooms: RoomService, uow: FakeUnitOfWork, ana: User, bob: User
) -> None:
    code = rooms.create_room(ana, "Friday game").code
    marko = _add_guest(uow, code, "Marko")
    _add_guest(uow, code, "Iva")
    rooms.join_room(bob, code)

    rooms.leave_room(ana, code)
    assert _players(rooms.get_room(bob, code)) == [("Marko", False), ("Iva", False), ("Bob", True)]

    rooms.leave_room(bob, code)
    room = rooms.get_room(marko, code)
    assert _players(room) == [("Marko", True), ("Iva", False)]
    assert room.host_id == marko.id


def test_guest_host_keeps_the_role_until_leaving(
    rooms: RoomService, uow: FakeUnitOfWork, ana: User, bob: User
) -> None:
    code = rooms.create_room(ana, "Friday game").code
    marko = _add_guest(uow, code, "Marko")
    rooms.leave_room(ana, code)

    assert _players(rooms.join_room(bob, code)) == [("Marko", True), ("Bob", False)]

    rooms.leave_room(marko, code)
    assert _players(rooms.join_room(marko, code)) == [("Bob", True), ("Marko", False)]
