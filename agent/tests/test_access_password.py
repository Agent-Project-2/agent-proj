import asyncio
import base64

import httpx2
import pytest
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route

from agent.app.access import HEALTH_PATH, AccessPassword, HealthCheck

PASSWORD = "시연-비밀번호"


def inner():
    async def home(_):
        return PlainTextResponse("game")

    return Starlette(routes=[Route("/", home), Route("/api/session", home, methods=["POST"])])


def basic(user, password):
    raw = f"{user}:{password}".encode()
    return {"authorization": "Basic " + base64.b64encode(raw).decode()}


def request(method, path, headers=None):
    async def run():
        transport = httpx2.ASGITransport(app=AccessPassword(inner(), PASSWORD))
        async with httpx2.AsyncClient(transport=transport, base_url="http://game.test") as http:
            return await http.request(method, path, headers=headers)

    return asyncio.run(run())


@pytest.mark.parametrize(
    "headers",
    [
        None,
        basic("evaluator", "wrong"),
        {"authorization": "Bearer token"},
        {"authorization": "Basic not-base64!"},
        {"authorization": "Basic " + base64.b64encode(PASSWORD.encode()).decode()},
    ],
)
def test_missing_or_wrong_password_is_rejected(headers):
    for method, path in (("GET", "/"), ("POST", "/api/session")):
        response = request(method, path, headers)
        assert response.status_code == 401
        assert response.headers["www-authenticate"].startswith("Basic ")
        assert response.text == "Authentication required"


def test_shared_password_accepts_any_user_name():
    for user in ("evaluator", "", "교수님"):
        response = request("GET", "/", basic(user, PASSWORD))
        assert response.status_code == 200
        assert response.text == "game"
    assert request("POST", "/api/session", basic("a", PASSWORD)).status_code == 200


def test_health_check_needs_no_password():
    response = request("GET", HEALTH_PATH)
    assert response.status_code == 200
    assert response.text == "ok"


def test_empty_password_is_refused():
    with pytest.raises(ValueError):
        AccessPassword(inner(), "")


def test_health_check_without_password_gate_keeps_game_open():
    async def run(path):
        transport = httpx2.ASGITransport(app=HealthCheck(inner()))
        async with httpx2.AsyncClient(transport=transport, base_url="http://game.test") as http:
            return await http.get(path)

    health = asyncio.run(run(HEALTH_PATH))
    assert (health.status_code, health.text) == (200, "ok")
    game = asyncio.run(run("/"))
    assert (game.status_code, game.text) == (200, "game")
