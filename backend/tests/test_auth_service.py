from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from app.application.auth_service import AuthService, hash_refresh_token
from app.domain.errors import AuthenticationError, ConflictError, ValidationError
from app.domain.rooms import NewRoom
from app.domain.users import NewGuest
from app.infrastructure.security import Argon2PasswordHasher, JwtAccessTokenCodec
from tests.fakes import FakeUnitOfWork

SECRET = "test-secret-key-that-is-long-enough-for-hs256"
PASSWORD = "correct-horse-1"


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
def registered(auth: AuthService) -> None:
    auth.register("Ana", "ana@example.com", PASSWORD)


# --- registration ----------------------------------------------------------------


def test_register_stores_hash_not_password(auth: AuthService, uow: FakeUnitOfWork) -> None:
    user = auth.register("Ana", " Ana@Example.com ", PASSWORD)

    assert user.password_hash != PASSWORD
    assert Argon2PasswordHasher().verify(user.password_hash, PASSWORD)
    assert user.email == "ana@example.com"
    assert uow.commits == 1


@pytest.mark.usefixtures("registered")
def test_register_rejects_username_differing_only_in_case(auth: AuthService) -> None:
    with pytest.raises(ConflictError, match="Username"):
        auth.register("ANA", "other@example.com", PASSWORD)


@pytest.mark.usefixtures("registered")
def test_register_rejects_duplicate_email(auth: AuthService) -> None:
    with pytest.raises(ConflictError, match="Email"):
        auth.register("bob", "ANA@example.com", PASSWORD)


@pytest.mark.parametrize("password", ["short1!", "onlyletters", "x" * 129 + "1"])
def test_register_rejects_weak_password(auth: AuthService, password: str) -> None:
    with pytest.raises(ValidationError):
        auth.register("ana", "ana@example.com", password)


@pytest.mark.parametrize("password", ["password1", "pass word", "pässwörd!"])
def test_register_accepts_digit_or_special_character(auth: AuthService, password: str) -> None:
    auth.register("ana", "ana@example.com", password)


@pytest.mark.parametrize("username", ["ab", "a" * 33, "has space", "ünï"])
def test_register_rejects_invalid_username(auth: AuthService, username: str) -> None:
    with pytest.raises(ValidationError):
        auth.register(username, "ana@example.com", PASSWORD)


# --- login / access tokens ---------------------------------------------------------


@pytest.mark.usefixtures("registered")
@pytest.mark.parametrize("username,password", [("Ana", "wrong-pass-1"), ("nobody", PASSWORD)])
def test_login_failures_are_indistinguishable(
    auth: AuthService, username: str, password: str
) -> None:
    with pytest.raises(AuthenticationError, match="Invalid username or password"):
        auth.login(username, password)


@pytest.mark.usefixtures("registered")
@pytest.mark.parametrize("password", ["", PASSWORD])
def test_guest_cannot_log_in(auth: AuthService, uow: FakeUnitOfWork, password: str) -> None:
    room = uow.rooms.add(NewRoom("ABC234", "room", host_id=1, host_display_name="Ana"))
    guest = uow.users.add_guest(NewGuest("guest_1", room.id))

    with pytest.raises(AuthenticationError, match="Invalid username or password"):
        auth.login(guest.username, password)

    assert uow.refresh_tokens.active_for_user(guest.id) == []


@pytest.mark.usefixtures("registered")
def test_login_is_case_insensitive_and_access_token_identifies_user(auth: AuthService) -> None:
    pair = auth.login("ana", PASSWORD)

    assert auth.user_from_access_token(pair.access_token).username == "Ana"


@pytest.mark.usefixtures("registered")
def test_expired_or_tampered_access_token_is_rejected(auth: AuthService) -> None:
    expired = JwtAccessTokenCodec(SECRET, timedelta(seconds=-1)).issue(1)
    forged = JwtAccessTokenCodec("another-secret-key-that-is-long-enough", timedelta(1)).issue(1)

    for token in (expired, forged, "not-a-jwt"):
        with pytest.raises(AuthenticationError):
            auth.user_from_access_token(token)


# --- refresh tokens ----------------------------------------------------------------


@pytest.mark.usefixtures("registered")
def test_refresh_rotates_token_and_keeps_original_expiry(
    auth: AuthService, uow: FakeUnitOfWork
) -> None:
    first = auth.login("Ana", PASSWORD)
    original = uow.refresh_tokens.get_by_hash_for_update(hash_refresh_token(first.refresh_token))

    second = auth.refresh(first.refresh_token)

    rotated = uow.refresh_tokens.get_by_hash_for_update(hash_refresh_token(second.refresh_token))
    assert original is not None and rotated is not None
    assert second.refresh_token != first.refresh_token
    assert rotated.expires_at == original.expires_at
    assert [t.id for t in uow.refresh_tokens.active_for_user(1)] == [rotated.id]


@pytest.mark.usefixtures("registered")
def test_reusing_rotated_token_revokes_all_sessions(auth: AuthService, uow: FakeUnitOfWork) -> None:
    stolen = auth.login("Ana", PASSWORD)
    auth.login("Ana", PASSWORD)  # a second, unrelated session
    newest = auth.refresh(stolen.refresh_token)

    with pytest.raises(AuthenticationError):
        auth.refresh(stolen.refresh_token)

    assert uow.refresh_tokens.active_for_user(1) == []
    with pytest.raises(AuthenticationError):
        auth.refresh(newest.refresh_token)


@pytest.mark.usefixtures("registered")
def test_expired_refresh_token_is_rejected(auth: AuthService, uow: FakeUnitOfWork) -> None:
    pair = auth.login("Ana", PASSWORD)
    token_id, token = next(iter(uow.refresh_tokens.tokens.items()))
    uow.refresh_tokens.tokens[token_id] = replace(
        token, expires_at=datetime.now(UTC) - timedelta(seconds=1)
    )

    with pytest.raises(AuthenticationError):
        auth.refresh(pair.refresh_token)


def test_unknown_refresh_token_is_rejected(auth: AuthService) -> None:
    with pytest.raises(AuthenticationError):
        auth.refresh("made-up-token")


@pytest.mark.usefixtures("registered")
def test_logout_revokes_refresh_token_and_is_idempotent(auth: AuthService) -> None:
    pair = auth.login("Ana", PASSWORD)

    auth.logout(pair.refresh_token)
    auth.logout(pair.refresh_token)

    with pytest.raises(AuthenticationError):
        auth.refresh(pair.refresh_token)
