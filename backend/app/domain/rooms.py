from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from app.domain.errors import PermissionDeniedError, ValidationError

ROOM_NAME_MAX_LENGTH = 50
DEFAULT_MAX_PLAYERS = 4
ROOM_CODE_LENGTH = 6
# No 0/O or 1/I, which are easy to mix up when a code is read out or typed.
ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class RoomStatus(StrEnum):
    OPEN = "open"


@dataclass(frozen=True)
class RoomPlayer:
    user_id: int
    display_name: str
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

    def ensure_member(self, user_id: int) -> None:
        if all(player.user_id != user_id for player in self.players):
            raise PermissionDeniedError("You are not a member of this room.")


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
