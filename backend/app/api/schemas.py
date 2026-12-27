from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr

# Only shape is checked here; the business rules (username/password policy) live in the
# domain and are applied by the application service.


class RegisterRequest(BaseModel):
    username: str
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    username: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None  # null for guests
    created_at: datetime
    is_guest: bool
    guest_room_code: str | None  # the only room a guest can use; null for registered users


class RoomCreate(BaseModel):
    name: str


class GuestJoin(BaseModel):
    display_name: str


class RoomPlayerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    username: str
    display_name: str
    is_guest: bool
    is_host: bool


class RoomRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    max_players: int
    players: list[RoomPlayerRead]
