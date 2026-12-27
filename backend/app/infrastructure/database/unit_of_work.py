from sqlalchemy.orm import Session

from app.infrastructure.database.repositories import (
    SqlAlchemyRefreshTokenRepository,
    SqlAlchemyRoomRepository,
    SqlAlchemyUserRepository,
)


class SqlAlchemyUnitOfWork:
    """Repositories sharing one session/transaction. Uncommitted work is rolled back when
    the session closes (see get_session)."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self.users = SqlAlchemyUserRepository(session)
        self.refresh_tokens = SqlAlchemyRefreshTokenRepository(session)
        self.rooms = SqlAlchemyRoomRepository(session)

    def commit(self) -> None:
        self._session.commit()
