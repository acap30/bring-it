"""Ports the application layer depends on; infrastructure provides the implementations."""

from datetime import datetime
from typing import Protocol

from app.domain.rooms import NewRoom, Room
from app.domain.users import NewGuest, NewUser, RefreshToken, User


class UserRepository(Protocol):
    def add(self, user: NewUser) -> User:
        """Persist a user. Raises ConflictError if username or email is taken."""
        ...

    def add_guest(self, guest: NewGuest) -> User:
        """Persist a guest of an existing room. Raises ConflictError if the username is taken."""
        ...

    def get_by_id(self, user_id: int) -> User | None: ...

    def get_by_username(self, username: str) -> User | None:
        """Case-insensitive lookup."""
        ...

    def get_by_email(self, email: str) -> User | None: ...


class RefreshTokenRepository(Protocol):
    def add(self, token: RefreshToken) -> None: ...

    def get_by_hash_for_update(self, token_hash: str) -> RefreshToken | None:
        """Fetch and lock the row until commit, so concurrent rotations serialize."""
        ...

    def revoke(self, token_id: int, at: datetime) -> None: ...

    def revoke_all_for_user(self, user_id: int, at: datetime) -> None: ...

    def revoke_all_for_room_guests(self, room_id: int, at: datetime) -> None:
        """Revoke the tokens of every guest of the room, including guests who have left."""
        ...


class RoomRepository(Protocol):
    def add(self, room: NewRoom) -> Room:
        """Persist a room with its host as first player. Raises ConflictError if the code
        is taken; the transaction stays usable, so the caller can retry."""
        ...

    def get_by_code(self, code: str) -> Room | None: ...

    def get_by_code_for_update(self, code: str) -> Room | None:
        """Fetch and lock the room until commit, so changes to its players serialize."""
        ...

    # The caller must hold the lock from get_by_code_for_update for the methods below.

    def activate_player(self, room_id: int, user_id: int, display_name: str) -> None:
        """Add a player who isn't the host, or bring back one who left. A returning player
        keeps the display name they first joined with."""
        ...

    def deactivate_player(self, room_id: int, user_id: int) -> None:
        """Mark a player as having left. They also stop being host."""
        ...

    def set_host(self, room_id: int, user_id: int) -> None:
        """Make an active player the host. The previous host must have left."""
        ...

    def end(self, room_id: int) -> None: ...


class UnitOfWork(Protocol):
    """One transaction. Nothing is persisted until commit()."""

    users: UserRepository
    refresh_tokens: RefreshTokenRepository
    rooms: RoomRepository

    def commit(self) -> None: ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password_hash: str, password: str) -> bool: ...


class AccessTokenCodec(Protocol):
    def issue(self, user_id: int) -> str: ...

    def decode(self, token: str) -> int:
        """Return the user id. Raises AuthenticationError if invalid or expired."""
        ...
