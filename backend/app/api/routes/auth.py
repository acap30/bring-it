from fastapi import APIRouter, status

from app.api.dependencies import AuthServiceDep
from app.api.schemas import LoginRequest, RefreshRequest, RegisterRequest, TokenPair, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, auth: AuthServiceDep) -> UserRead:
    user = auth.register(body.username, body.email, body.password)
    return UserRead.model_validate(user)


@router.post("/login")
def login(body: LoginRequest, auth: AuthServiceDep) -> TokenPair:
    pair = auth.login(body.username, body.password)
    return TokenPair.model_validate(pair, from_attributes=True)


@router.post("/refresh")
def refresh(body: RefreshRequest, auth: AuthServiceDep) -> TokenPair:
    pair = auth.refresh(body.refresh_token)
    return TokenPair.model_validate(pair, from_attributes=True)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: RefreshRequest, auth: AuthServiceDep) -> None:
    auth.logout(body.refresh_token)
