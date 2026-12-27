from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from app.domain.errors import ConflictError, PermissionDeniedError, ValidationError

ROOM_NAME_MAX_LENGTH = 50
DEFAULT_MAX_PLAYERS = 4
ROOM_CODE_LENGTH = 6
# No 0/O or 1/I, which are easy to mix up when a code is read out or typed.
ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class RoomStatus(StrEnum):
    OPEN = "open"
    ENDED = "ended"


@dataclass(frozen=True)
class RoomPlayer:
    user_id: int
    username: str
    display_name: str
    is_guest: bool
    is_host: bool
    joined_at: datetime


@dataclass(frozen=True)
class Room:
    id: int
    code: str
    host_id: int
    name: str
    max_players: int
    status: RoomStatus
    created_at: datetime
    players: tuple[RoomPlayer, ...]
    """Active players only, in the order they joined."""

    def is_member(self, user_id: int) -> bool:
        return any(player.user_id == user_id for player in self.players)

    def ensure_member(self, user_id: int) -> None:
        if not self.is_member(user_id):
            raise PermissionDeniedError("You are not a member of this room.")

    def ensure_joinable(self) -> None:
        if self.status is not RoomStatus.OPEN:
            raise ConflictError("This room is no longer available.")
        if len(self.players) >= self.max_players:
            raise ConflictError("This room is full.")

    def next_host(self, leaving_user_id: int) -> RoomPlayer | None:
        """Who is host once this player has left: the current host if they stay, otherwise
        the registered user who joined earliest, or the earliest guest if only guests are
        left. None if nobody is left."""
        remaining = [player for player in self.players if player.user_id != leaving_user_id]
        current = next((player for player in remaining if player.is_host), None)
        # min() returns the first match, and players are in the order they joined.
        return current or min(remaining, key=lambda player: player.is_guest, default=None)


@dataclass(frozen=True)
class NewRoom:
    """A room that has not been persisted yet. Its host is also its first player."""

    code: str
    name: str
    host_id: int
    host_display_name: str
    max_players: int = DEFAULT_MAX_PLAYERS


def validate_room_name(name: str) -> str:
    name = name.strip()
    if not 1 <= len(name) <= ROOM_NAME_MAX_LENGTH:
        raise ValidationError(f"Room name must be 1-{ROOM_NAME_MAX_LENGTH} characters long.")
    return name


def normalize_room_code(code: str) -> str:
    return code.strip().upper()
