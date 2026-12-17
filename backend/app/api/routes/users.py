from fastapi import APIRouter

from app.api.dependencies import CurrentUser
from app.api.schemas import UserRead

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
def read_me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)
