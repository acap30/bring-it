"""In-memory UnitOfWork that mimics the MySQL behaviour the service relies on."""

from dataclasses import replace
from datetime import UTC, datetime

from app.domain.errors import ConflictError
from app.domain.rooms import NewRoom, Room, RoomPlayer, RoomStatus
from app.domain.users import NewGuest, NewUser, RefreshToken, User


class FakeUserRepository:
    def __init__(self, rooms: "FakeRoomRepository") -> None:
        self.users: dict[int, User] = {}
        self._rooms = rooms

    def add(self, user: NewUser) -> User:
        # Like the unique indexes under a case-insensitive collation.
        if self.get_by_username(user.username) or self.get_by_email(user.email):
            raise ConflictError("Username or email is already registered.")
        stored = User(
            id=len(self.users) + 1,
            username=user.username,
            email=user.email,
            password_hash=user.password_hash,
            created_at=datetime.now(UTC),
        )
        self.users[stored.id] = stored
        return stored

    def add_guest(self, guest: NewGuest) -> User:
        if self.get_by_username(guest.username):
            raise ConflictError("Username or email is already registered.")
        stored = User(
            id=len(self.users) + 1,
            username=guest.username,
            email=None,
            password_hash=None,
            created_at=datetime.now(UTC),
            is_guest=True,
            guest_room_id=guest.guest_room_id,
            guest_room_code=self._rooms.by_id(guest.guest_room_id).code,
        )
        self.users[stored.id] = stored
        return stored

    def get_by_id(self, user_id: int) -> User | None:
        user = self.users.get(user_id)
        return user and self._with_room_status(user)

    def _with_room_status(self, user: User) -> User:
        if user.guest_room_id is None:
            return user
        room = self._rooms.by_id(user.guest_room_id)
        return replace(user, guest_room_ended=room.status is RoomStatus.ENDED)

    def get_by_username(self, username: str) -> User | None:
        return next(
            (u for u in self.users.values() if u.username.lower() == username.lower()), None
        )

    def get_by_email(self, email: str) -> User | None:
        return next(
            (u for u in self.users.values() if u.email and u.email.lower() == email.lower()), None
        )


class FakeRefreshTokenRepository:
    def __init__(self) -> None:
        self.tokens: dict[int, RefreshToken] = {}
        self.users: dict[int, User] = {}  # set by FakeUnitOfWork

    def add(self, token: RefreshToken) -> None:
        token_id = len(self.tokens) + 1
        self.tokens[token_id] = replace(token, id=token_id)

    def get_by_hash_for_update(self, token_hash: str) -> RefreshToken | None:
        return next((t for t in self.tokens.values() if t.token_hash == token_hash), None)

    def revoke(self, token_id: int, at: datetime) -> None:
        token = self.tokens[token_id]
        if token.revoked_at is None:
            self.tokens[token_id] = replace(token, revoked_at=at)

    def revoke_all_for_user(self, user_id: int, at: datetime) -> None:
        for token in list(self.tokens.values()):
            if token.user_id == user_id:
                assert token.id is not None
                self.revoke(token.id, at)

    def revoke_all_for_room_guests(self, room_id: int, at: datetime) -> None:
        for user in self.users.values():
            if user.guest_room_id == room_id:
                self.revoke_all_for_user(user.id, at)

    def active_for_user(self, user_id: int) -> list[RefreshToken]:
        return [t for t in self.tokens.values() if t.user_id == user_id and not t.is_revoked]


class FakeRoomRepository:
    def __init__(self) -> None:
        self.rooms: dict[str, Room] = {}
        self._display_names: dict[tuple[int, int], str] = {}  # kept after a player leaves
        self.users: dict[int, User] = {}  # set by FakeUnitOfWork, like a join on users

    def add(self, room: NewRoom) -> Room:
        if room.code in self.rooms:
            raise ConflictError("Room code is already in use.")
        now = datetime.now(UTC)
        stored = Room(
            id=len(self.rooms) + 1,
            code=room.code,
            host_id=room.host_id,
            name=room.name,
            max_players=room.max_players,
            status=RoomStatus.OPEN,
            created_at=now,
            players=(
                self._player(room.host_id, room.host_display_name, is_host=True),
            ),
        )
        self.rooms[room.code] = stored
        return stored

    def get_by_code(self, code: str) -> Room | None:
        return self.rooms.get(code)

    def get_by_code_for_update(self, code: str) -> Room | None:
        return self.rooms.get(code)

    def activate_player(self, room_id: int, user_id: int, display_name: str) -> None:
        room = self.by_id(room_id)
        display_name = self._display_names.setdefault((room_id, user_id), display_name)
        player = self._player(user_id, display_name, is_host=False)
        self.rooms[room.code] = replace(room, players=(*room.players, player))

    def deactivate_player(self, room_id: int, user_id: int) -> None:
        room = self.by_id(room_id)
        remaining = tuple(p for p in room.players if p.user_id != user_id)
        self.rooms[room.code] = replace(room, players=remaining)

    def set_host(self, room_id: int, user_id: int) -> None:
        room = self.by_id(room_id)
        players = tuple(
            replace(p, is_host=True) if p.user_id == user_id else p for p in room.players
        )
        self.rooms[room.code] = replace(room, host_id=user_id, players=players)

    def end(self, room_id: int) -> None:
        room = self.by_id(room_id)
        self.rooms[room.code] = replace(room, status=RoomStatus.ENDED)

    def _player(self, user_id: int, display_name: str, is_host: bool) -> RoomPlayer:
        user = self.users[user_id]
        return RoomPlayer(
            user_id=user_id,
            username=user.username,
            display_name=display_name,
            is_guest=user.is_guest,
            is_host=is_host,
            joined_at=datetime.now(UTC),
        )

    def by_id(self, room_id: int) -> Room:
        return next(room for room in self.rooms.values() if room.id == room_id)


class FakeUnitOfWork:
    """Changes apply immediately; commit() only counts calls."""

    def __init__(self) -> None:
        self.rooms = FakeRoomRepository()
        self.users = FakeUserRepository(self.rooms)
        self.rooms.users = self.users.users
        self.refresh_tokens = FakeRefreshTokenRepository()
        self.refresh_tokens.users = self.users.users
        self.commits = 0

    def commit(self) -> None:
        self.commits += 1
