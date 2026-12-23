"""Issue #934: no WebSocket handshake from another website's page is accepted.

The check sits at the one door every socket passes (``errors.ClosedWebSocketRoute``), so the sweep below walks
``app.routes``: a socket added later is covered, and one added off the door fails here. The first ASGI message
the app sends is read and nothing after it runs, so "refused" means refused before any data.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from ofo_app import errors
from ofo_app.api_models import ApiModel
from ofo_app.main import create_app
from starlette.routing import Mount, WebSocketRoute

#: tests_app/conftest.py sets FRONTEND_ORIGIN to :4173 when CI has not
EVIL = "https://evil.example"
VITE_CONFIG = Path(__file__).resolve().parent.parent / "frontend" / "vite.config.js"


class ProbeOut(ApiModel):
    probed: bool


def _app():
    app = create_app()

    async def probe(socket: errors.ClosedSocket) -> None:  # added AFTER create_app: a future socket is covered too
        await socket.send(ProbeOut(probed=True))

    errors.add_socket_route(app, errors.ClosedWebSocketRoute("/api/probe-socket", probe, message_models=(ProbeOut,)))
    return app


def _socket_routes(app) -> list[WebSocketRoute]:
    return [route for route in app.routes if isinstance(route, WebSocketRoute)]


class _Answered(Exception):
    pass


async def _handshake(app, path: str, headers: dict[str, str]) -> dict:
    """The app's first answer to a handshake, as sent over ASGI (what uvicorn turns into 101 or 403)."""
    sent: list[dict] = []

    async def receive() -> dict:
        return {"type": "websocket.connect"}

    async def send(message: dict) -> None:
        sent.append(message)
        raise _Answered

    scope = {"type": "websocket", "asgi": {"version": "3.0"}, "scheme": "ws", "path": path, "raw_path": path.encode(),
             "root_path": "", "query_string": b"", "server": ("127.0.0.1", 8000), "client": ("127.0.0.1", 50000),
             "subprotocols": [], "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()]}
    with pytest.raises(_Answered):
        await app(scope, receive, send)
    return sent[0]


async def _answers(app, headers: dict[str, str]) -> dict[str, str]:
    return {route.path: (await _handshake(app, route.path, headers))["type"] for route in _socket_routes(app)}


def test_every_socket_passes_the_door():
    app = _app()
    routes = _socket_routes(app)
    assert {"/api/strategies/live", "/api/market/chain/live", "/api/market/indices/live"} <= {r.path for r in routes}
    assert [r.path for r in routes if type(r) is not errors.ClosedWebSocketRoute] == []
    assert [r for r in app.routes if isinstance(r, Mount)] == []  # a mounted app would hide its sockets from the sweep


@pytest.mark.parametrize("headers", [
    {"Origin": EVIL, "Host": "127.0.0.1:8000"},
    {"Origin": "null", "Host": "127.0.0.1:8000"},
    {"Origin": "http://127.0.0.1:3000", "Host": "127.0.0.1:8000"},  # another local app, straight to the API
    {"Origin": "http://127.0.0.1:4173.evil.example", "Host": "127.0.0.1:8000"},
    {"Origin": EVIL, "Host": "127.0.0.1:5173", "Sec-Fetch-Site": "cross-site"},  # through the dev proxy
    {"Origin": "http://localhost:3000", "Host": "localhost:5173", "Sec-Fetch-Site": "same-site"},
    {"Origin": EVIL, "Host": "127.0.0.1:8000", "Sec-Fetch-Site": "something-new"},
    {"Origin": "http://[evil", "Host": "127.0.0.1:8000"},  # malformed Origin or Host: refused, never an exception
    {"Origin": "http://127.0.0.1:8000", "Host": "[bad"},
    {"Origin": "http://127.0.0.1:4173", "Host": "[bad"},
])
async def test_another_sites_handshake_is_refused_on_every_socket(headers):
    app = _app()
    answers = await _answers(app, headers)
    assert len(answers) == len(_socket_routes(app)) >= 4  # noqa: PLR2004
    assert set(answers.values()) == {"websocket.close"}, answers
    assert (await _handshake(app, "/api/probe-socket", headers))["code"] == 1008  # noqa: PLR2004


@pytest.mark.parametrize("headers", [
    # the owner's app: the Vite socket proxies keep the browser's Host, whatever port and name the page is at
    {"Origin": "http://127.0.0.1:5173", "Host": "127.0.0.1:5173"},
    {"Origin": "http://localhost:5173", "Host": "localhost:5173"},
    {"Origin": "http://127.0.0.1:4225", "Host": "127.0.0.1:4225", "Sec-Fetch-Site": "same-origin"},
    {"Origin": "http://127.0.0.1:4173", "Host": "127.0.0.1:8000"},  # the configured FRONTEND_ORIGIN
    {"Host": "127.0.0.1:8000"},  # no browser: scripts and tests
])
async def test_the_apps_own_handshake_is_accepted_on_every_socket(headers):
    app = _app()
    answers = await _answers(app, headers)
    assert set(answers.values()) == {"websocket.accept"}, answers


def test_the_vite_socket_proxies_keep_the_browsers_host():
    """The accepted cases above rest on this: a rewritten Host would refuse the owner's own page."""
    entries = [line for line in VITE_CONFIG.read_text(encoding="utf-8").splitlines() if "ws: true" in line]
    assert len(entries) >= 3 and all(f"'{path}'" in "".join(entries) for path in (  # noqa: PLR2004
        "/api/strategies/live", "/api/market/chain/live", "/api/market/indices/live")), entries
    assert [line for line in entries if "changeOrigin" in line or "rewriteWsOrigin" in line] == []
