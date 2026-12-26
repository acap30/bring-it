from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.errors import ConflictError
from app.domain.rooms import NewRoom, Room, RoomPlayer, RoomStatus
from app.domain.users import NewUser, RefreshToken, User
from app.infrastructure.database.models import (
    RefreshTokenModel,
    RoomModel,
    RoomPlayerModel,
    UserModel,
)


def _to_db(value: datetime) -> datetime:
    # Whole seconds, matching what MySQL DATETIME stores (see models.utcnow_naive).
    return value.astimezone(UTC).replace(tzinfo=None, microsecond=0)


def _from_db(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC)


def _user(model: UserModel) -> User:
    return User(
        id=model.id,
        username=model.username,
        email=model.email,
        password_hash=model.password_hash,
        created_at=_from_db(model.created_at),
    )


def _refresh_token(model: RefreshTokenModel) -> RefreshToken:
    return RefreshToken(
        id=model.id,
        user_id=model.user_id,
        token_hash=model.token_hash,
        expires_at=_from_db(model.expires_at),
        revoked_at=_from_db(model.revoked_at) if model.revoked_at else None,
    )


def _room(model: RoomModel, players: Iterable[RoomPlayerModel]) -> Room:
    return Room(
        id=model.id,
        code=model.code,
        host_id=model.host_id,
        name=model.name,
        max_players=model.max_players,
        status=RoomStatus(model.status),
        created_at=_from_db(model.created_at),
        players=tuple(
            RoomPlayer(
                user_id=player.user_id,
                display_name=player.display_name,
                is_host=player.is_host,
                joined_at=_from_db(player.joined_at),
            )
            for player in players
        ),
    )


class SqlAlchemyUserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, user: NewUser) -> User:
        model = UserModel(
            username=user.username, email=user.email, password_hash=user.password_hash
        )
        try:
            # Savepoint: a unique-key violation rolls back only this insert, leaving the
            # surrounding transaction usable.
            with self._session.begin_nested():
                self._session.add(model)
        except IntegrityError as exc:
            raise ConflictError("Username or email is already registered.") from exc
        return _user(model)

    def get_by_id(self, user_id: int) -> User | None:
        model = self._session.get(UserModel, user_id)
        return _user(model) if model else None

    def get_by_username(self, username: str) -> User | None:
        # The column collation makes this comparison case-insensitive.
        model = self._session.scalar(select(UserModel).where(UserModel.username == username))
        return _user(model) if model else None

    def get_by_email(self, email: str) -> User | None:
        model = self._session.scalar(select(UserModel).where(UserModel.email == email))
        return _user(model) if model else None


class SqlAlchemyRefreshTokenRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, token: RefreshToken) -> None:
        self._session.add(
            RefreshTokenModel(
                user_id=token.user_id,
                token_hash=token.token_hash,
                expires_at=_to_db(token.expires_at),
            )
        )
        self._session.flush()

    def get_by_hash_for_update(self, token_hash: str) -> RefreshToken | None:
        model = self._session.scalar(
            select(RefreshTokenModel)
            .where(RefreshTokenModel.token_hash == token_hash)
            .with_for_update()
        )
        return _refresh_token(model) if model else None

    def revoke(self, token_id: int, at: datetime) -> None:
        self._session.execute(
            update(RefreshTokenModel)
            .where(RefreshTokenModel.id == token_id, RefreshTokenModel.revoked_at.is_(None))
            .values(revoked_at=_to_db(at))
        )

    def revoke_all_for_user(self, user_id: int, at: datetime) -> None:
        self._session.execute(
            update(RefreshTokenModel)
            .where(RefreshTokenModel.user_id == user_id, RefreshTokenModel.revoked_at.is_(None))
            .values(revoked_at=_to_db(at))
        )


class SqlAlchemyRoomRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, room: NewRoom) -> Room:
        model = RoomModel(
            code=room.code,
            host_id=room.host_id,
            name=room.name,
            max_players=room.max_players,
            status=RoomStatus.OPEN.value,
        )
        try:
            # Savepoint: if the code is taken, the caller can retry in the same transaction.
            with self._session.begin_nested():
                self._session.add(model)
                self._session.flush()  # assigns model.id
                host = RoomPlayerModel(
                    room_id=model.id,
                    user_id=room.host_id,
                    display_name=room.host_display_name,
                    is_host=True,
                )
                self._session.add(host)
        except IntegrityError as exc:
            raise ConflictError("Room code is already in use.") from exc
        return _room(model, [host])

    def get_by_code(self, code: str) -> Room | None:
        model = self._session.scalar(select(RoomModel).where(RoomModel.code == code))
        if model is None:
            return None
        players = self._session.scalars(
            select(RoomPlayerModel)
            .where(RoomPlayerModel.room_id == model.id, RoomPlayerModel.is_active.is_(True))
            .order_by(RoomPlayerModel.joined_at, RoomPlayerModel.id)
        )
        return _room(model, players)
