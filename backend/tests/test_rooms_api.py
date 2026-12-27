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
        "players": [
            {
                "user_id": 1,
                "username": "Ana",
                "display_name": "Ana",
                "is_guest": False,
                "is_host": True,
            }
        ],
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
    new_player = {
        "user_id": 2,
        "username": "Bob",
        "display_name": "Bob",
        "is_guest": False,
        "is_host": False,
    }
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


def test_join_as_guest_without_login(client: TestClient) -> None:
    room = client.post(
        "/rooms", json={"name": "Friday game"}, headers=_auth_headers(client, "Ana")
    ).json()
    url = f"/rooms/{room['code']}"

    joined = client.post(f"{url}/join-as-guest", json={"display_name": "Marko"})

    assert joined.status_code == 201
    guest = {"Authorization": f"Bearer {joined.json()['access_token']}"}
    me = client.get("/users/me", headers=guest).json()
    assert me["is_guest"] is True and me["guest_room_code"] == room["code"]
    new_player = {
        "user_id": me["id"],
        "username": me["username"],
        "display_name": "Marko",
        "is_guest": True,
        "is_host": False,
    }
    read = client.get(url, headers=guest)
    assert read.status_code == 200
    assert read.json()["players"] == [*room["players"], new_player]


def test_failed_guest_join_status_codes(client: TestClient) -> None:
    ana = _auth_headers(client, "Ana")
    room = client.post("/rooms", json={"name": "Friday game"}, headers=ana).json()
    url = f"/rooms/{room['code']}/join-as-guest"
    guest = {"display_name": "Marko"}

    assert client.post("/rooms/NOSUCH/join-as-guest", json=guest).status_code == 404
    assert client.post(url, json={"display_name": "a b"}).status_code == 422
    assert client.post(url, json={}).status_code == 422
    client.post(f"/rooms/{room['code']}/leave", headers=ana)
    assert client.post(url, json=guest).status_code == 409


def _join_as_guest(client: TestClient, code: str) -> dict[str, str]:
    joined = client.post(f"/rooms/{code}/join-as-guest", json={"display_name": "Marko"})
    assert joined.status_code == 201
    return {"Authorization": f"Bearer {joined.json()['access_token']}"}


def test_guest_is_limited_to_its_room_and_enters_another_as_a_new_guest(
    client: TestClient,
) -> None:
    ana = _auth_headers(client, "Ana")
    own, other = (
        client.post("/rooms", json={"name": name}, headers=ana).json()["code"]
        for name in ("own", "other")
    )
    guest = _join_as_guest(client, own)

    assert client.post("/rooms", json={"name": "mine"}, headers=guest).status_code == 403
    assert client.post(f"/rooms/{other}/join", headers=guest).status_code == 403

    # Joining as a guest ignores the session that comes with the request.
    joined = client.post(
        f"/rooms/{other}/join-as-guest", json={"display_name": "Marko"}, headers=guest
    )
    new_guest = {"Authorization": f"Bearer {joined.json()['access_token']}"}
    old_me = client.get("/users/me", headers=guest).json()
    new_me = client.get("/users/me", headers=new_guest).json()
    assert old_me["id"] != new_me["id"]
    assert (old_me["guest_room_code"], new_me["guest_room_code"]) == (own, other)
    assert client.get(f"/rooms/{own}", headers=guest).status_code == 200
    assert client.get(f"/rooms/{other}", headers=guest).status_code == 403
    assert client.get(f"/rooms/{other}", headers=new_guest).status_code == 200


def test_guest_tokens_return_401_after_the_room_ends(client: TestClient) -> None:
    ana = _auth_headers(client, "Ana")
    code = client.post("/rooms", json={"name": "Friday game"}, headers=ana).json()["code"]
    pair = client.post(f"/rooms/{code}/join-as-guest", json={"display_name": "Marko"}).json()
    guest = {"Authorization": f"Bearer {pair['access_token']}"}
    client.post(f"/rooms/{code}/leave", headers=ana)
    assert client.get("/users/me", headers=guest).status_code == 200

    assert client.post(f"/rooms/{code}/leave", headers=guest).status_code == 204

    assert client.get("/users/me", headers=guest).status_code == 401
    assert client.post(f"/rooms/{code}/join", headers=guest).status_code == 401
    refresh = client.post("/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert refresh.status_code == 401
    assert client.get("/users/me", headers=ana).status_code == 200
