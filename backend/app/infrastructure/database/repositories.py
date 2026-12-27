from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, Row, Select, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.errors import ConflictError
from app.domain.rooms import NewRoom, Room, RoomPlayer, RoomStatus
from app.domain.users import NewGuest, NewUser, RefreshToken, User
from app.infrastructure.database.models import (
    RefreshTokenModel,
    RoomModel,
    RoomPlayerModel,
    UserModel,
    utcnow_naive,
)


def _to_db(value: datetime) -> datetime:
    # Whole seconds, matching what MySQL DATETIME stores (see models.utcnow_naive).
    return value.astimezone(UTC).replace(tzinfo=None, microsecond=0)


def _from_db(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC)


def _user(model: UserModel, guest_room: RoomModel | None) -> User:
    return User(
        id=model.id,
        username=model.username,
        email=model.email,
        password_hash=model.password_hash,
        created_at=_from_db(model.created_at),
        is_guest=model.is_guest,
        guest_room_id=model.guest_room_id,
        guest_room_code=guest_room.code if guest_room else None,
        guest_room_ended=guest_room is not None and guest_room.status == RoomStatus.ENDED.value,
    )


def _refresh_token(model: RefreshTokenModel) -> RefreshToken:
    return RefreshToken(
        id=model.id,
        user_id=model.user_id,
        token_hash=model.token_hash,
        expires_at=_from_db(model.expires_at),
        revoked_at=_from_db(model.revoked_at) if model.revoked_at else None,
    )


def _room(model: RoomModel, players: Iterable[Row[RoomPlayerModel, str, bool]]) -> Room:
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
                username=username,
                display_name=player.display_name,
                is_guest=is_guest,
                is_host=player.is_host,
                joined_at=_from_db(player.joined_at),
            )
            for player, username, is_guest in players
        ),
    )


class SqlAlchemyUserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, user: NewUser) -> User:
        return self._insert(
            UserModel(username=user.username, email=user.email, password_hash=user.password_hash)
        )

    def add_guest(self, guest: NewGuest) -> User:
        return self._insert(
            UserModel(
                username=guest.username, is_guest=True, guest_room_id=guest.guest_room_id
            )
        )

    def _insert(self, model: UserModel) -> User:
        try:
            # Savepoint: a unique-key violation rolls back only this insert, leaving the
            # surrounding transaction usable.
            with self._session.begin_nested():
                self._session.add(model)
        except IntegrityError as exc:
            raise ConflictError("Username or email is already registered.") from exc
        return self._to_domain(model)

    def _to_domain(self, model: UserModel) -> User:
        room = None
        if model.guest_room_id is not None:
            # populate_existing: the status must be current, even if the room is already loaded.
            room = self._session.get(RoomModel, model.guest_room_id, populate_existing=True)
        return _user(model, room)

    def get_by_id(self, user_id: int) -> User | None:
        model = self._session.get(UserModel, user_id)
        return self._to_domain(model) if model else None

    def get_by_username(self, username: str) -> User | None:
        # The column collation makes this comparison case-insensitive.
        model = self._session.scalar(select(UserModel).where(UserModel.username == username))
        return self._to_domain(model) if model else None

    def get_by_email(self, email: str) -> User | None:
        model = self._session.scalar(select(UserModel).where(UserModel.email == email))
        return self._to_domain(model) if model else None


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

    def revoke_all_for_room_guests(self, room_id: int, at: datetime) -> None:
        guest_ids = select(UserModel.id).where(UserModel.guest_room_id == room_id)
        self._session.execute(
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.user_id.in_(guest_ids), RefreshTokenModel.revoked_at.is_(None)
            )
            .values(revoked_at=_to_db(at)),
            execution_options={"synchronize_session": False},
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
                self._session.add(
                    RoomPlayerModel(
                        room_id=model.id,
                        user_id=room.host_id,
                        display_name=room.host_display_name,
                        is_host=True,
                    )
                )
        except IntegrityError as exc:
            raise ConflictError("Room code is already in use.") from exc
        stored = self._load(select(RoomModel).where(RoomModel.id == model.id))
        assert stored is not None
        return stored

    def get_by_code(self, code: str) -> Room | None:
        return self._load(select(RoomModel).where(RoomModel.code == code))

    def get_by_code_for_update(self, code: str) -> Room | None:
        # The players are read after the lock is granted. That read sees what the previous
        # lock holder committed because the engine uses READ COMMITTED (see engine.py).
        return self._load(select(RoomModel).where(RoomModel.code == code).with_for_update())

    def activate_player(self, room_id: int, user_id: int, display_name: str) -> None:
        player = self._session.scalar(select(RoomPlayerModel).where(*_is_player(room_id, user_id)))
        if player is None:
            player = RoomPlayerModel(
                room_id=room_id, user_id=user_id, display_name=display_name
            )
            self._session.add(player)
        player.is_host = False
        player.is_active = True
        player.joined_at = utcnow_naive()
        self._session.flush()

    def deactivate_player(self, room_id: int, user_id: int) -> None:
        self._session.execute(
            update(RoomPlayerModel)
            .where(*_is_player(room_id, user_id))
            .values(is_active=False, is_host=False)
        )

    def set_host(self, room_id: int, user_id: int) -> None:
        self._session.execute(
            update(RoomPlayerModel).where(*_is_player(room_id, user_id)).values(is_host=True)
        )
        self._session.execute(
            update(RoomModel).where(RoomModel.id == room_id).values(host_id=user_id)
        )

    def end(self, room_id: int) -> None:
        self._session.execute(
            update(RoomModel)
            .where(RoomModel.id == room_id)
            .values(status=RoomStatus.ENDED.value)
        )

    def _load(self, query: Select[tuple[RoomModel]]) -> Room | None:
        # populate_existing: use the fetched values even for rows this session already holds.
        fresh = {"populate_existing": True}
        model = self._session.scalar(query, execution_options=fresh)
        if model is None:
            return None
        players = self._session.execute(
            select(RoomPlayerModel, UserModel.username, UserModel.is_guest)
            .join(UserModel, UserModel.id == RoomPlayerModel.user_id)
            .where(RoomPlayerModel.room_id == model.id, RoomPlayerModel.is_active.is_(True))
            .order_by(RoomPlayerModel.joined_at, RoomPlayerModel.id),
            execution_options=fresh,
        )
        return _room(model, players)


def _is_player(room_id: int, user_id: int) -> tuple[ColumnElement[bool], ...]:
    return (RoomPlayerModel.room_id == room_id, RoomPlayerModel.user_id == user_id)
