from datetime import timedelta
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.application.auth_service import AuthService
from app.application.guest_service import GuestService
from app.application.room_service import RoomService
from app.core.config import get_settings
from app.domain.errors import AuthenticationError
from app.domain.interfaces import UnitOfWork
from app.domain.users import User
from app.infrastructure.database.session import get_session
from app.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from app.infrastructure.security import Argon2PasswordHasher, JwtAccessTokenCodec

# auto_error=False: a missing header goes through our own AuthenticationError (401).
bearer_scheme = HTTPBearer(auto_error=False)


def get_uow(session: Annotated[Session, Depends(get_session)]) -> UnitOfWork:
    return SqlAlchemyUnitOfWork(session)


def get_auth_service(uow: Annotated[UnitOfWork, Depends(get_uow)]) -> AuthService:
    settings = get_settings()
    access_ttl = timedelta(minutes=settings.access_token_expire_minutes)
    return AuthService(
        uow=uow,
        hasher=Argon2PasswordHasher(),
        access_tokens=JwtAccessTokenCodec(settings.jwt_secret_key.get_secret_value(), access_ttl),
        access_token_ttl=access_ttl,
        refresh_token_ttl=timedelta(hours=settings.refresh_token_expire_hours),
    )


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def get_room_service(uow: Annotated[UnitOfWork, Depends(get_uow)]) -> RoomService:
    return RoomService(uow)


RoomServiceDep = Annotated[RoomService, Depends(get_room_service)]


def get_guest_service(
    uow: Annotated[UnitOfWork, Depends(get_uow)], auth: AuthServiceDep
) -> GuestService:
    # FastAPI resolves get_uow once per request, so `auth` holds this same unit of work.
    return GuestService(uow, auth)


GuestServiceDep = Annotated[GuestService, Depends(get_guest_service)]


def get_current_user(
    auth: AuthServiceDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    if credentials is None:
        raise AuthenticationError("Not authenticated.")
    return auth.user_from_access_token(credentials.credentials)


# Add to any route that requires a logged-in user. Room-level permission checks (M3+)
# build on this and raise PermissionDeniedError (403).
CurrentUser = Annotated[User, Depends(get_current_user)]
