import re
from dataclasses import dataclass
from datetime import datetime

from app.domain.errors import PermissionDeniedError, ValidationError

USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_-]{3,32}")
PASSWORD_MIN_LENGTH = 8
# Bounds hashing cost; argon2 would accept anything.
PASSWORD_MAX_LENGTH = 128


@dataclass(frozen=True)
class User:
    """A registered user, or a guest bound to one room. Guests have no email or password;
    registered users have no guest room."""

    id: int
    username: str
    email: str | None
    password_hash: str | None
    created_at: datetime
    is_guest: bool = False
    guest_room_id: int | None = None
    guest_room_code: str | None = None
    guest_room_ended: bool = False

    def ensure_can_create_rooms(self) -> None:
        if self.is_guest:
            raise PermissionDeniedError("Guests can't create rooms.")

    def ensure_can_join(self, room_id: int) -> None:
        if self.is_guest and self.guest_room_id != room_id:
            raise PermissionDeniedError("Guests can only join their own room.")


@dataclass(frozen=True)
class NewUser:
    """A registered user that has not been persisted yet (no id or timestamp)."""

    username: str
    email: str
    password_hash: str


@dataclass(frozen=True)
class NewGuest:
    """A guest that has not been persisted yet."""

    username: str
    guest_room_id: int


@dataclass(frozen=True)
class RefreshToken:
    id: int | None
    user_id: int
    token_hash: str
    expires_at: datetime
    revoked_at: datetime | None = None

    def is_expired(self, now: datetime) -> bool:
        return now >= self.expires_at

    @property
    def is_revoked(self) -> bool:
        return self.revoked_at is not None


def validate_username(username: str) -> str:
    if not USERNAME_PATTERN.fullmatch(username):
        raise ValidationError(
            "Username must be 3-32 characters: letters, digits, underscore or hyphen."
        )
    return username


def validate_display_name(name: str) -> str:
    """The name a guest picks. It follows the username rules but doesn't have to be unique."""
    if not USERNAME_PATTERN.fullmatch(name):
        raise ValidationError(
            "Display name must be 3-32 characters: letters, digits, underscore or hyphen."
        )
    return name


def validate_password(password: str) -> str:
    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        raise ValidationError(
            f"Password must be {PASSWORD_MIN_LENGTH}-{PASSWORD_MAX_LENGTH} characters long."
        )
    if all(char.isalpha() for char in password):
        raise ValidationError("Password must contain at least one number or special character.")
    return password


def normalize_email(email: str) -> str:
    return email.strip().lower()
