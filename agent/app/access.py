"""Shared-password access gate for the evaluation deployment."""

import base64
import binascii
import hmac

HEALTH_PATH = "/healthz"


class HealthCheck:
    """Answer the host's health probe at HEALTH_PATH, with or without the password gate (#182)."""

    def __init__(self, app):
        self._app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"] == HEALTH_PATH:
            await _respond(send, 200, b"ok")
            return
        await self._app(scope, receive, send)


class AccessPassword:
    """Optional shared-password gate (HTTP Basic) for the evaluation deployment (#182).

    Any user name is accepted; only the password is compared. The health path stays open
    so the host can probe the service without credentials.
    """

    def __init__(self, app, password: str):
        if not password:
            raise ValueError("An access password must not be empty")
        self._app = app
        self._password = password.encode()

    def _authorized(self, scope) -> bool:
        for name, value in scope.get("headers", ()):
            if name != b"authorization":
                continue
            kind, _, encoded = value.partition(b" ")
            if kind.lower() != b"basic":
                return False
            try:
                _, separator, password = base64.b64decode(encoded, validate=True).partition(b":")
            except (binascii.Error, ValueError):
                return False
            return bool(separator) and hmac.compare_digest(password, self._password)
        return False

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            await self._app(scope, receive, send)
            return
        if scope["type"] == "http" and scope["path"] == HEALTH_PATH:
            await _respond(send, 200, b"ok")
            return
        if self._authorized(scope):
            await self._app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        await _respond(
            send,
            401,
            b"Authentication required",
            ((b"www-authenticate", b'Basic realm="muyeon", charset="UTF-8"'),),
        )


async def _respond(send, status, body, headers=()):
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"text/plain; charset=utf-8"),
                (b"cache-control", b"no-store"),
                *headers,
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
