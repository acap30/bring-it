from datetime import UTC, datetime

from sqlalchemy import (
    CHAR,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.rooms import ROOM_CODE_LENGTH, ROOM_NAME_MAX_LENGTH
from app.infrastructure.database.base import Base

# Case-insensitive collation: the unique indexes make "Ana" and "ana" clash, and lookups
# by username ignore case. Set explicitly so it does not depend on the database default.
MYSQL_TABLE_ARGS = {"mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_0900_ai_ci"}


def utcnow_naive() -> datetime:
    """Datetimes are stored as naive UTC in whole seconds (MySQL DATETIME rounds fractions).
    NOW() is not used because it follows the server's time zone."""
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


class UserModel(Base):
    __tablename__ = "users"
    __table_args__ = MYSQL_TABLE_ARGS

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(32), unique=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)


class RefreshTokenModel(Base):
    __tablename__ = "refresh_tokens"
    __table_args__ = MYSQL_TABLE_ARGS

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)


class RoomModel(Base):
    __tablename__ = "rooms"
    __table_args__ = MYSQL_TABLE_ARGS

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(ROOM_CODE_LENGTH), unique=True)
    host_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(ROOM_NAME_MAX_LENGTH))
    max_players: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)


class RoomPlayerModel(Base):
    __tablename__ = "room_players"
    # One row per user and room: leaving clears is_active, and rejoining sets it again.
    __table_args__ = (UniqueConstraint("room_id", "user_id"), MYSQL_TABLE_ARGS)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    room_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("rooms.id"))
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    display_name: Mapped[str] = mapped_column(String(32))
    is_host: Mapped[bool] = mapped_column(Boolean)
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
