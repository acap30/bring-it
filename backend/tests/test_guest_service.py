import re
from datetime import timedelta

import pytest

from app.application import guest_service
from app.application.auth_service import AuthService
from app.application.guest_service import (
    MAX_USERNAME_ATTEMPTS,
    GuestService,
    generate_guest_username,
)
from app.application.room_service import RoomService
from app.domain.errors import ConflictError, DomainError, NotFoundError, ValidationError
from app.domain.users import USERNAME_PATTERN, NewUser, User
from app.infrastructure.security import Argon2PasswordHasher, JwtAccessTokenCodec
from tests.fakes import FakeUnitOfWork

SECRET = "test-secret-key-that-is-long-enough-for-hs256"


@pytest.fixture
def uow() -> FakeUnitOfWork:
    return FakeUnitOfWork()


@pytest.fixture
def auth(uow: FakeUnitOfWork) -> AuthService:
    return AuthService(
        uow=uow,
        hasher=Argon2PasswordHasher(),
        access_tokens=JwtAccessTokenCodec(SECRET, timedelta(minutes=15)),
        access_token_ttl=timedelta(minutes=15),
        refresh_token_ttl=timedelta(hours=24),
    )


@pytest.fixture
def guests(uow: FakeUnitOfWork, auth: AuthService) -> GuestService:
    return GuestService(uow, auth)


@pytest.fixture
def host(uow: FakeUnitOfWork) -> User:
    return uow.users.add(NewUser("Ana", "ana@example.com", "h"))


@pytest.fixture
def code(uow: FakeUnitOfWork, host: User) -> str:
    return RoomService(uow).create_room(host, "Friday game").code


def _assert_join_leaves_nothing(
    uow: FakeUnitOfWork, guests: GuestService, code: str, name: str, error: type[DomainError]
) -> None:
    before = (dict(uow.users.users), dict(uow.refresh_tokens.tokens), dict(uow.rooms.rooms))
    commits = uow.commits

    with pytest.raises(error):
        guests.join_room(code, name)

    assert (uow.users.users, uow.refresh_tokens.tokens, uow.rooms.rooms) == before
    assert uow.commits == commits


def test_join_creates_a_logged_in_guest_in_the_room(
    uow: FakeUnitOfWork, auth: AuthService, guests: GuestService, code: str
) -> None:
    commits = uow.commits

    pair = guests.join_room(code.lower(), "Marko")

    assert uow.commits == commits + 1
    guest = auth.user_from_access_token(pair.access_token)
    assert guest.is_guest and guest.guest_room_code == code
    player = uow.rooms.rooms[code].players[-1]
    assert (player.user_id, player.username) == (guest.id, guest.username)
    assert (player.display_name, player.is_guest, player.is_host) == ("Marko", True, False)
    assert auth.refresh(pair.refresh_token).access_token


def test_failed_join_creates_nothing(
    uow: FakeUnitOfWork, guests: GuestService, host: User, code: str
) -> None:
    _assert_join_leaves_nothing(uow, guests, "NOSUCH", "Marko", NotFoundError)
    for name in ("", "ab", "a" * 33, "has space"):
        _assert_join_leaves_nothing(uow, guests, code, name, ValidationError)

    for _ in range(3):
        guests.join_room(code, "Marko")  # display names may repeat
    _assert_join_leaves_nothing(uow, guests, code, "Late", ConflictError)

    ended = RoomService(uow).create_room(host, "ended").code
    RoomService(uow).leave_room(host, ended)
    _assert_join_leaves_nothing(uow, guests, ended, "Marko", ConflictError)


def test_generated_username_is_a_valid_username() -> None:
    name = generate_guest_username()

    assert re.fullmatch(r"guest_[0-9a-f]{8}", name)
    assert USERNAME_PATTERN.fullmatch(name)


def test_taken_username_is_retried_a_limited_number_of_times(
    uow: FakeUnitOfWork, guests: GuestService, code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    names = iter(["guest_a", "guest_a", "guest_b", *["guest_a"] * MAX_USERNAME_ATTEMPTS])
    monkeypatch.setattr(guest_service, "generate_guest_username", lambda: next(names))

    guests.join_room(code, "Marko")
    guests.join_room(code, "Marko")

    assert [p.username for p in uow.rooms.rooms[code].players] == ["Ana", "guest_a", "guest_b"]
    _assert_join_leaves_nothing(uow, guests, code, "Marko", ConflictError)
    assert next(names, None) is None
