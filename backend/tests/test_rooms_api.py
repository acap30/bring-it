import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.dependencies import get_uow
from tests.fakes import FakeUnitOfWork

PASSWORD = "correct-horse-1"


@pytest.fixture(autouse=True)
def fake_uow(app: FastAPI) -> FakeUnitOfWork:
    uow = FakeUnitOfWork()
    app.dependency_overrides[get_uow] = lambda: uow
    return uow


def _auth_headers(client: TestClient, username: str) -> dict[str, str]:
    client.post(
        "/auth/register",
        json={"username": username, "email": f"{username}@example.com", "password": PASSWORD},
    )
    login = client.post("/auth/login", json={"username": username, "password": PASSWORD})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_create_and_read_room(client: TestClient) -> None:
    headers = _auth_headers(client, "Ana")

    created = client.post("/rooms", json={"name": "Friday game"}, headers=headers)

    assert created.status_code == 201
    room = created.json()
    assert room == {
        "code": room["code"],
        "name": "Friday game",
        "max_players": 4,
        "players": [{"user_id": 1, "display_name": "Ana", "is_host": True}],
    }
    read = client.get(f"/rooms/{room['code'].lower()}", headers=headers)
    assert read.status_code == 200
    assert read.json() == room


def test_rooms_require_login(client: TestClient, fake_uow: FakeUnitOfWork) -> None:
    assert client.post("/rooms", json={"name": "Friday game"}).status_code == 401
    assert client.get("/rooms/ABCDEF").status_code == 401
    assert client.post("/rooms/ABCDEF/join").status_code == 401
    assert client.post("/rooms/ABCDEF/leave").status_code == 401
    assert fake_uow.rooms.rooms == {}


def test_invalid_name_returns_422(client: TestClient) -> None:
    response = client.post("/rooms", json={"name": "  "}, headers=_auth_headers(client, "Ana"))

    assert response.status_code == 422


def test_non_member_gets_403_and_unknown_code_404(client: TestClient) -> None:
    room = client.post(
        "/rooms", json={"name": "Friday game"}, headers=_auth_headers(client, "Ana")
    ).json()
    bob = _auth_headers(client, "Bob")

    assert client.get(f"/rooms/{room['code']}", headers=bob).status_code == 403
    assert client.get("/rooms/NOSUCH", headers=bob).status_code == 404


def test_join_and_leave(client: TestClient) -> None:
    ana, bob = _auth_headers(client, "Ana"), _auth_headers(client, "Bob")
    room = client.post("/rooms", json={"name": "Friday game"}, headers=ana).json()
    url = f"/rooms/{room['code']}"

    joined = client.post(f"{url}/join", headers=bob)

    assert joined.status_code == 200
    new_player = {"user_id": 2, "display_name": "Bob", "is_host": False}
    assert joined.json() == {**room, "players": [*room["players"], new_player]}

    left = client.post(f"{url}/leave", headers=bob)
    assert left.status_code == 204
    assert left.content == b""
    assert client.post(f"{url}/leave", headers=bob).status_code == 403
    assert client.get(url, headers=bob).status_code == 403


def test_join_ended_room_returns_409_and_unknown_code_404(client: TestClient) -> None:
    ana = _auth_headers(client, "Ana")
    room = client.post("/rooms", json={"name": "Friday game"}, headers=ana).json()
    client.post(f"/rooms/{room['code']}/leave", headers=ana)

    ended = client.post(f"/rooms/{room['code']}/join", headers=ana)

    assert ended.status_code == 409
    assert ended.json() == {"detail": "This room is no longer available."}
    assert client.post("/rooms/NOSUCH/join", headers=ana).status_code == 404
    assert client.post("/rooms/NOSUCH/leave", headers=ana).status_code == 404
