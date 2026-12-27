import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.domain.errors import AuthenticationError, ConflictError
from app.domain.interfaces import AccessTokenCodec, PasswordHasher, UnitOfWork
from app.domain.users import (
    NewUser,
    RefreshToken,
    User,
    normalize_email,
    validate_password,
    validate_username,
)

INVALID_CREDENTIALS = "Invalid username or password."
INVALID_REFRESH_TOKEN = "Invalid or expired refresh token."
ROOM_ENDED = "This room has ended."


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str
    expires_in: int  # access token lifetime in seconds


def hash_refresh_token(raw_token: str) -> str:
    # Refresh tokens are 256-bit random values, so a fast hash is enough to make a
    # leaked database row useless; a slow password hash would add nothing.
    return hashlib.sha256(raw_token.encode()).hexdigest()


def _utcnow() -> datetime:
    return datetime.now(UTC)


class AuthService:
    def __init__(
        self,
        uow: UnitOfWork,
        hasher: PasswordHasher,
        access_tokens: AccessTokenCodec,
        access_token_ttl: timedelta,
        refresh_token_ttl: timedelta,
    ) -> None:
        self._uow = uow
        self._hasher = hasher
        self._access_tokens = access_tokens
        self._access_token_ttl = access_token_ttl
        self._refresh_token_ttl = refresh_token_ttl

    def register(self, username: str, email: str, password: str) -> User:
        username = validate_username(username)
        email = normalize_email(email)
        validate_password(password)

        if self._uow.users.get_by_username(username) is not None:
            raise ConflictError("Username is already taken.")
        if self._uow.users.get_by_email(email) is not None:
            raise ConflictError("Email is already registered.")

        # add() also raises ConflictError if a concurrent registration wins the race.
        user = self._uow.users.add(
            NewUser(username=username, email=email, password_hash=self._hasher.hash(password))
        )
        self._uow.commit()
        return user

    def login(self, username: str, password: str) -> TokenPair:
        user = self._uow.users.get_by_username(username)
        if user is None or user.password_hash is None:
            # Unknown username, or a guest: guests have no password and can't log in.
            # Hashing costs the same as verifying, so both take as long as a wrong
            # password and response timing does not reveal which names exist.
            self._hasher.hash(password)
            raise AuthenticationError(INVALID_CREDENTIALS)
        if not self._hasher.verify(user.password_hash, password):
            raise AuthenticationError(INVALID_CREDENTIALS)

        pair = self.start_session(user.id)
        self._uow.commit()
        return pair

    def start_session(self, user_id: int) -> TokenPair:
        """Issue tokens for a new session. The caller commits."""
        return self._issue_tokens(
            user_id, refresh_expires_at=_utcnow() + self._refresh_token_ttl
        )

    def refresh(self, raw_token: str) -> TokenPair:
        now = _utcnow()
        token = self._uow.refresh_tokens.get_by_hash_for_update(hash_refresh_token(raw_token))
        if token is None or token.is_expired(now):
            raise AuthenticationError(INVALID_REFRESH_TOKEN)
        if token.is_revoked:
            # A rotated-out token came back: it was stolen or replayed. Kill every
            # session of this user so whoever holds the newer token is logged out too.
            self._uow.refresh_tokens.revoke_all_for_user(token.user_id, at=now)
            self._uow.commit()
            raise AuthenticationError(INVALID_REFRESH_TOKEN)
        # Ending a room revokes its guests' tokens, but a refresh running at that moment can
        # still store a new one. Checking here makes that token useless.
        self._active_user(token.user_id)

        assert token.id is not None
        self._uow.refresh_tokens.revoke(token.id, at=now)
        # The new token keeps the original expiry: a session never outlives 24h from login.
        pair = self._issue_tokens(token.user_id, refresh_expires_at=token.expires_at)
        self._uow.commit()
        return pair

    def logout(self, raw_token: str) -> None:
        """Idempotent: unknown, expired or already revoked tokens are ignored."""
        token = self._uow.refresh_tokens.get_by_hash_for_update(hash_refresh_token(raw_token))
        if token is None or token.is_revoked:
            return
        assert token.id is not None
        self._uow.refresh_tokens.revoke(token.id, at=_utcnow())
        self._uow.commit()

    def user_from_access_token(self, access_token: str) -> User:
        return self._active_user(self._access_tokens.decode(access_token))

    def _active_user(self, user_id: int) -> User:
        """The user, unless they are a guest whose room has ended."""
        user = self._uow.users.get_by_id(user_id)
        if user is None:
            raise AuthenticationError("User no longer exists.")
        if user.guest_room_ended:
            raise AuthenticationError(ROOM_ENDED)
        return user

    def _issue_tokens(self, user_id: int, refresh_expires_at: datetime) -> TokenPair:
        raw_refresh = secrets.token_urlsafe(32)
        self._uow.refresh_tokens.add(
            RefreshToken(
                id=None,
                user_id=user_id,
                token_hash=hash_refresh_token(raw_refresh),
                expires_at=refresh_expires_at,
            )
        )
        return TokenPair(
            access_token=self._access_tokens.issue(user_id),
            refresh_token=raw_refresh,
            expires_in=int(self._access_token_ttl.total_seconds()),
        )
