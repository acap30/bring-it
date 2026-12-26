from fastapi import APIRouter, status

from app.api.dependencies import CurrentUser, RoomServiceDep
from app.api.schemas import RoomCreate, RoomRead

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_room(body: RoomCreate, user: CurrentUser, rooms: RoomServiceDep) -> RoomRead:
    return RoomRead.model_validate(rooms.create_room(user, body.name))


@router.get("/{code}")
def read_room(code: str, user: CurrentUser, rooms: RoomServiceDep) -> RoomRead:
    return RoomRead.model_validate(rooms.get_room(user, code))
