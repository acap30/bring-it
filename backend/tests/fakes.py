"""In-memory UnitOfWork that mimics the MySQL behaviour the service relies on."""

from dataclasses import replace
from datetime import UTC, datetime

from app.domain.errors import ConflictError
from app.domain.rooms import NewRoom, Room, RoomPlayer, RoomStatus
from app.domain.users import NewUser, RefreshToken, User


class FakeUserRepository:
    def __init__(self) -> None:
        self.users: dict[int, User] = {}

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

    def get_by_id(self, user_id: int) -> User | None:
        return self.users.get(user_id)

    def get_by_username(self, username: str) -> User | None:
        return next(
            (u for u in self.users.values() if u.username.lower() == username.lower()), None
        )

    def get_by_email(self, email: str) -> User | None:
        return next((u for u in self.users.values() if u.email.lower() == email.lower()), None)


class FakeRefreshTokenRepository:
    def __init__(self) -> None:
        self.tokens: dict[int, RefreshToken] = {}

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

    def active_for_user(self, user_id: int) -> list[RefreshToken]:
        return [t for t in self.tokens.values() if t.user_id == user_id and not t.is_revoked]


class FakeRoomRepository:
    def __init__(self) -> None:
        self.rooms: dict[str, Room] = {}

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
                RoomPlayer(
                    user_id=room.host_id,
                    display_name=room.host_display_name,
                    is_host=True,
                    joined_at=now,
                ),
            ),
        )
        self.rooms[room.code] = stored
        return stored

    def get_by_code(self, code: str) -> Room | None:
        return self.rooms.get(code)


class FakeUnitOfWork:
    """Changes apply immediately; commit() only counts calls."""

    def __init__(self) -> None:
        self.users = FakeUserRepository()
        self.refresh_tokens = FakeRefreshTokenRepository()
        self.rooms = FakeRoomRepository()
        self.commits = 0

    def commit(self) -> None:
        self.commits += 1
