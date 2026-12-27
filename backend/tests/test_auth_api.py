import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.dependencies import get_auth_service, get_uow
from app.domain.rooms import NewRoom
from app.domain.users import NewGuest
from tests.fakes import FakeUnitOfWork

REGISTER = {"username": "Ana", "email": "ana@example.com", "password": "correct-horse-1"}


@pytest.fixture(autouse=True)
def fake_uow(app: FastAPI) -> FakeUnitOfWork:
    uow = FakeUnitOfWork()
    app.dependency_overrides[get_uow] = lambda: uow
    return uow


def _login(client: TestClient) -> dict[str, str]:
    client.post("/auth/register", json=REGISTER)
    response = client.post(
        "/auth/login", json={"username": "ana", "password": REGISTER["password"]}
    )
    assert response.status_code == 200
    return response.json()


def test_register_returns_user_without_password(client: TestClient) -> None:
    response = client.post("/auth/register", json=REGISTER)

    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "Ana"
    assert "password" not in body and "password_hash" not in body


def test_register_duplicate_returns_409(client: TestClient) -> None:
    client.post("/auth/register", json=REGISTER)

    response = client.post("/auth/register", json={**REGISTER, "email": "x@example.com"})

    assert response.status_code == 409


@pytest.mark.parametrize(
    "override", [{"password": "onlyletters"}, {"email": "not-an-email"}, {"username": "a b"}]
)
def test_register_invalid_input_returns_422(client: TestClient, override: dict) -> None:
    response = client.post("/auth/register", json={**REGISTER, **override})

    assert response.status_code == 422


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer garbage"}])
def test_me_requires_valid_token(client: TestClient, headers: dict) -> None:
    response = client.get("/users/me", headers=headers)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_me_with_token_from_login(client: TestClient) -> None:
    tokens = _login(client)

    response = client.get(
        "/users/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "Ana"
    assert body["is_guest"] is False and body["guest_room_code"] is None


def test_me_as_guest_shows_the_guests_room(client: TestClient, fake_uow: FakeUnitOfWork) -> None:
    _login(client)
    room = fake_uow.rooms.add(NewRoom("ABC234", "room", host_id=1, host_display_name="Ana"))
    guest = fake_uow.users.add_guest(NewGuest("guest_1", room.id))
    token = get_auth_service(fake_uow)._access_tokens.issue(guest.id)

    response = client.get("/users/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["is_guest"] is True
    assert body["guest_room_code"] == "ABC234"
    assert body["email"] is None


def test_refresh_token_is_not_accepted_as_access_token(client: TestClient) -> None:
    tokens = _login(client)

    response = client.get(
        "/users/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"}
    )

    assert response.status_code == 401
