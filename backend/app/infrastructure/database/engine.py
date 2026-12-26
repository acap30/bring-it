from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    """Create the engine lazily so importing the app never opens a connection."""
    settings = get_settings()
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        echo=settings.debug,
        # Reads made after waiting for a row lock must see what the previous holder committed.
        # Under MySQL's default (REPEATABLE READ) they would use the snapshot taken by the
        # transaction's first read, e.g. the login check, and could overfill a room.
        isolation_level="READ COMMITTED",
    )


def check_database_connection() -> bool:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        return False


def dispose_engine() -> None:
    if get_engine.cache_info().currsize:
        get_engine().dispose()
