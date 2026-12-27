from fastapi import APIRouter, status

from app.api.dependencies import CurrentUser, GuestServiceDep, RoomServiceDep
from app.api.schemas import GuestJoin, RoomCreate, RoomRead, TokenPair

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_room(body: RoomCreate, user: CurrentUser, rooms: RoomServiceDep) -> RoomRead:
    return RoomRead.model_validate(rooms.create_room(user, body.name))


@router.get("/{code}")
def read_room(code: str, user: CurrentUser, rooms: RoomServiceDep) -> RoomRead:
    return RoomRead.model_validate(rooms.get_room(user, code))


@router.post("/{code}/join")
def join_room(code: str, user: CurrentUser, rooms: RoomServiceDep) -> RoomRead:
    return RoomRead.model_validate(rooms.join_room(user, code))


@router.post("/{code}/join-as-guest", status_code=status.HTTP_201_CREATED)
def join_room_as_guest(code: str, body: GuestJoin, guests: GuestServiceDep) -> TokenPair:
    """Public. Always creates a new guest; any Authorization header is ignored."""
    pair = guests.join_room(code, body.display_name)
    return TokenPair.model_validate(pair, from_attributes=True)


@router.post("/{code}/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave_room(code: str, user: CurrentUser, rooms: RoomServiceDep) -> None:
    rooms.leave_room(user, code)
