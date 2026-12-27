import secrets

from app.application.auth_service import AuthService, TokenPair
from app.application.room_service import found_room
from app.domain.errors import ConflictError
from app.domain.interfaces import UnitOfWork
from app.domain.rooms import normalize_room_code
from app.domain.users import NewGuest, User, validate_display_name

MAX_USERNAME_ATTEMPTS = 5


def generate_guest_username() -> str:
    return f"guest_{secrets.token_hex(4)}"


class GuestService:
    def __init__(self, uow: UnitOfWork, auth: AuthService) -> None:
        """`auth` must use the same unit of work, so a guest and its tokens commit together."""
        self._uow = uow
        self._auth = auth

    def join_room(self, code: str, display_name: str) -> TokenPair:
        """Create a new guest in the room and log it in. If this fails, nothing is stored."""
        display_name = validate_display_name(display_name)
        # Locked until commit, so simultaneous joins can't exceed the room's capacity.
        room = found_room(self._uow.rooms.get_by_code_for_update(normalize_room_code(code)))
        room.ensure_joinable()
        guest = self._add_with_unique_username(room.id)
        self._uow.rooms.activate_player(room.id, guest.id, display_name=display_name)
        pair = self._auth.start_session(guest.id)
        self._uow.commit()
        return pair

    def _add_with_unique_username(self, room_id: int) -> User:
        for _ in range(MAX_USERNAME_ATTEMPTS):
            try:
                return self._uow.users.add_guest(NewGuest(generate_guest_username(), room_id))
            except ConflictError:
                continue  # The username is taken: try another one.
        raise ConflictError("Could not generate a unique guest name. Please try again.")
