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
    email: str
    created_at: datetime


class RoomCreate(BaseModel):
    name: str


class RoomPlayerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    display_name: str
    is_host: bool


class RoomRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    max_players: int
    players: list[RoomPlayerRead]
