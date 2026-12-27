import secrets
from datetime import UTC, datetime

from app.domain.errors import ConflictError, NotFoundError
from app.domain.interfaces import UnitOfWork
from app.domain.rooms import (
    ROOM_CODE_ALPHABET,
    ROOM_CODE_LENGTH,
    NewRoom,
    Room,
    normalize_room_code,
    validate_room_name,
)
from app.domain.users import User

MAX_CODE_ATTEMPTS = 5


def generate_room_code() -> str:
    return "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(ROOM_CODE_LENGTH))


def found_room(room: Room | None) -> Room:
    if room is None:
        raise NotFoundError("Room not found.")
    return room


class RoomService:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def create_room(self, user: User, name: str) -> Room:
        user.ensure_can_create_rooms()
        name = validate_room_name(name)
        room = self._add_with_unique_code(user, name)
        self._uow.commit()
        return room

    def get_room(self, user: User, code: str) -> Room:
        room = found_room(self._uow.rooms.get_by_code(normalize_room_code(code)))
        room.ensure_member(user.id)
        return room

    def join_room(self, user: User, code: str) -> Room:
        """Idempotent: joining a room you are already in changes nothing."""
        room = self._lock_room(code)
        user.ensure_can_join(room.id)
        if room.is_member(user.id):
            return room
        room.ensure_joinable()
        self._uow.rooms.activate_player(room.id, user.id, display_name=user.username)
        joined = found_room(self._uow.rooms.get_by_code(room.code))
        self._uow.commit()
        return joined

    def leave_room(self, user: User, code: str) -> None:
        room = self._lock_room(code)
        room.ensure_member(user.id)
        self._uow.rooms.deactivate_player(room.id, user.id)
        next_host = room.next_host(leaving_user_id=user.id)
        if next_host is None:
            self._uow.rooms.end(room.id)
            self._uow.refresh_tokens.revoke_all_for_room_guests(room.id, at=datetime.now(UTC))
        elif not next_host.is_host:
            self._uow.rooms.set_host(room.id, next_host.user_id)
        self._uow.commit()

    def _lock_room(self, code: str) -> Room:
        return found_room(self._uow.rooms.get_by_code_for_update(normalize_room_code(code)))

    def _add_with_unique_code(self, user: User, name: str) -> Room:
        for _ in range(MAX_CODE_ATTEMPTS):
            new_room = NewRoom(
                code=generate_room_code(),
                name=name,
                host_id=user.id,
                host_display_name=user.username,
            )
            try:
                return self._uow.rooms.add(new_room)
            except ConflictError:
                continue  # The code is taken: try another one.
        raise ConflictError("Could not generate a unique room code. Please try again.")
