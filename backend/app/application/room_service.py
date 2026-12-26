import secrets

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


class RoomService:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def create_room(self, user: User, name: str) -> Room:
        name = validate_room_name(name)
        room = self._add_with_unique_code(user, name)
        self._uow.commit()
        return room

    def get_room(self, user: User, code: str) -> Room:
        room = self._uow.rooms.get_by_code(normalize_room_code(code))
        if room is None:
            raise NotFoundError("Room not found.")
        room.ensure_member(user.id)
        return room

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
