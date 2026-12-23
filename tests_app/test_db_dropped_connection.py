"""#631: a pooled connection that died (closed by the server or network, or silently black-holed as a broken SSH tunnel
leaves it) must not fail the next request. A local TCP proxy stands for the network; the engine is the app's own."""
from __future__ import annotations

import asyncio
import time
from urllib.parse import urlsplit, urlunsplit

import pytest
from ofo_app import db
from ofo_app.config import get_settings
from sqlalchemy import text

HELD_SECONDS = 20  # a request must be answered well inside this on a black-holed connection


class Proxy:
    """Forwards to the real PostgreSQL. ``cut`` closes every open link; ``blackhole`` keeps them open and silent."""

    def __init__(self, host: str, port: int) -> None:
        self.host, self.port = host, port
        self.links: list[tuple[asyncio.StreamWriter, asyncio.StreamWriter, list]] = []

    async def start(self) -> int:
        self.server = await asyncio.start_server(self._serve, "127.0.0.1", 0)
        return self.server.sockets[0].getsockname()[1]

    async def _serve(self, reader, writer) -> None:
        up_reader, up_writer = await asyncio.open_connection(self.host, self.port)
        dead: list = []
        self.links.append((writer, up_writer, dead))

        async def pump(src, dst):
            while data := await src.read(65536):
                if not dead:
                    dst.write(data)
                    await dst.drain()
            dst.close()
        await asyncio.gather(pump(reader, up_writer), pump(up_reader, writer), return_exceptions=True)

    async def cut(self) -> None:
        for a, b, _ in self.links:
            a.transport.abort()
            b.transport.abort()
        self.links.clear()
        await asyncio.sleep(0.2)

    def blackhole(self) -> None:  # the links open now go silent; new ones work
        for _, _, dead in self.links:
            dead.append(True)


@pytest.fixture
async def proxied(app_engine, monkeypatch):
    url = urlsplit(app_engine.url.render_as_string(hide_password=False))
    proxy = Proxy(url.hostname, url.port or 5432)
    port = await proxy.start()
    netloc = f"{url.netloc.rsplit('@', 1)[0]}@127.0.0.1:{port}"
    monkeypatch.setenv("DATABASE_URL", urlunsplit(url._replace(netloc=netloc)))
    for f in (get_settings, db.get_engine, db.get_sessionmaker):
        f.cache_clear()
    yield proxy
    for a, b, _ in proxy.links:
        a.transport.abort()
        b.transport.abort()
    proxy.server.close()
    await db.get_engine().dispose()
    for f in (get_settings, db.get_engine, db.get_sessionmaker):
        f.cache_clear()


async def _read() -> int:
    async with db.get_sessionmaker()() as session:
        return (await session.execute(text("SELECT 1"))).scalar_one()


async def test_the_next_request_after_a_dropped_connection_succeeds(proxied):
    assert await _read() == 1
    await proxied.cut()
    assert await _read() == 1


async def test_the_next_request_after_a_silently_dead_connection_is_answered(proxied):
    assert await _read() == 1
    proxied.blackhole()
    started = time.monotonic()
    assert await asyncio.wait_for(_read(), HELD_SECONDS * 2) == 1
    assert time.monotonic() - started < HELD_SECONDS


async def test_two_pooled_connections_that_both_went_silent_do_not_fail_a_request(proxied):
    async with db.get_sessionmaker()() as a, db.get_sessionmaker()() as b:
        await a.execute(text("SELECT 1"))
        await b.execute(text("SELECT 1"))
    proxied.blackhole()
    started = time.monotonic()
    assert await _read() == 1 and await _read() == 1
    assert time.monotonic() - started < HELD_SECONDS


async def test_a_request_given_up_during_the_test_of_a_dead_connection_frees_its_slot(proxied):
    """A caller with a shorter limit than the ping (the app's 2 s catalogue read) must not hang on the dead link."""
    assert await _read() == 1
    proxied.blackhole()
    started = time.monotonic()
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(_read(), 1)
    assert time.monotonic() - started < HELD_SECONDS
    assert db.get_engine().pool.checkedout() == 0 and await _read() == 1
