"""PR 1041: one stop reaches a role's process MORE THAN ONCE (a service stop signals the process group, and the
supervisor forwards the same stop). Real processes, real signals; the role's cleanup is held open until the test
releases it, so a repeated signal always lands inside it. No elapsed-time assertions: the timeouts only catch a hang."""
from __future__ import annotations

import asyncio
import contextlib
import os
import signal
import sys
from pathlib import Path

import pytest
from ofo_app import db
from sqlalchemy import text

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Windows delivers no SIGTERM and has no process groups")

_ROOT = Path(__file__).resolve().parents[1]
_BACKEND = Path(db.__file__).parent.parent
_SUPERVISOR = _ROOT / "scripts" / "orchestrator" / "supervise_worker.py"
_HANG = 60
_LOCK_KEY = 1041_001

_HEAD = """
import asyncio, os, signal, sys, time
from ofo.broker import egress
egress.install()
from ofo_app import process_stop
signal.signal(signal.SIGINT, signal.default_int_handler)  # a test run in the background inherits "ignored"
"""

_HELD_ROLE = _HEAD + """
async def role():
    try:
        print("ready", os.getpid(), flush=True)
        await asyncio.sleep(120)
    finally:
        print("cleaning", flush=True)
        while not os.path.exists(sys.argv[1]):
            await asyncio.sleep(0.02)
        print("cleaned", flush=True)
    return 0

sys.exit(process_stop.run_role(role))
"""

_LOCKING_ROLE = _HEAD + """
from sqlalchemy import text
from ofo_app import db

async def role():
    async with db.get_engine().connect() as conn:
        await conn.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": int(sys.argv[1])})
        print("ready", os.getpid(), flush=True)
        await conn.execute(text("SELECT pg_sleep(25)"))
    return 0

sys.exit(process_stop.run_role(role))
"""


def _env(**extra: str) -> dict[str, str]:
    return {**os.environ, "PYTHONPATH": str(_BACKEND), **extra}


async def _start(*cmd: str, **extra: str) -> asyncio.subprocess.Process:
    return await asyncio.create_subprocess_exec(  # its own process group: a group signal reaches only these
        *cmd, env=_env(**extra), cwd=_BACKEND, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
        start_new_session=True)


async def _until(process: asyncio.subprocess.Process, word: str, seen: list[str]) -> str:
    while True:
        line = (await asyncio.wait_for(process.stdout.readline(), _HANG)).decode()
        assert line, f"ended before {word!r}:\n{''.join(seen)}"
        seen.append(line)
        if line.startswith(word):
            return line


async def _end(process: asyncio.subprocess.Process, seen: list[str]) -> str:
    out, _ = await asyncio.wait_for(process.communicate(), _HANG)
    return "".join(seen) + out.decode()


def _kill_group(process: asyncio.subprocess.Process) -> None:
    with contextlib.suppress(ProcessLookupError):  # only the group this test started
        os.killpg(process.pid, signal.SIGKILL)


_STOPS = {
    "service stop: SIGTERM to the group": lambda sup, _w: os.killpg(sup, signal.SIGTERM),
    "SIGTERM to the supervisor alone": lambda sup, _w: os.kill(sup, signal.SIGTERM),
    "Ctrl-C: SIGINT to the group": lambda sup, _w: os.killpg(sup, signal.SIGINT),
    "SIGINT to the supervisor alone": lambda sup, _w: os.kill(sup, signal.SIGINT),
    "worker signalled before the supervisor": lambda sup, w: (os.kill(w, signal.SIGTERM), os.kill(sup, signal.SIGTERM)),
}


@pytest.mark.parametrize("stop", list(_STOPS))
async def test_a_stop_of_a_supervised_role_runs_its_whole_cleanup_and_does_not_restart_it(tmp_path, stop):
    release = tmp_path / "release"
    supervisor = await _start(sys.executable, str(_SUPERVISOR), "--", sys.executable, "-c", _HELD_ROLE, str(release))
    seen: list[str] = []
    try:
        worker = int((await _until(supervisor, "ready", seen)).split()[1])
        _STOPS[stop](supervisor.pid, worker)
        await _until(supervisor, "cleaning", seen)
        for again in (signal.SIGTERM, signal.SIGINT, signal.SIGTERM):  # the same stop, from other senders
            os.kill(worker, again)
        release.touch()
        out = await _end(supervisor, seen)
    finally:
        _kill_group(supervisor)
    assert "cleaned" in out, out
    assert supervisor.returncode == 0 and out.count("ready ") == 1 and "restarting" not in out, out


@pytest.mark.parametrize("first", [signal.SIGTERM, signal.SIGINT], ids=["SIGTERM", "SIGINT"])
async def test_a_role_on_its_own_finishes_cleaning_and_ends_by_the_signal_that_stopped_it(tmp_path, first):
    release = tmp_path / "release"
    role = await _start(sys.executable, "-c", _HELD_ROLE, str(release))
    seen: list[str] = []
    try:
        await _until(role, "ready", seen)
        role.send_signal(first)
        await _until(role, "cleaning", seen)
        role.send_signal(signal.SIGTERM)
        role.send_signal(signal.SIGINT)
        release.touch()
        out = await _end(role, seen)
    finally:
        _kill_group(role)
    assert "cleaned" in out and role.returncode == -first, out


async def test_a_stop_that_lands_as_the_role_returns_does_not_cut_the_close(tmp_path):
    program = _HEAD + """
async def close_db():
    await asyncio.sleep(0.05)
    print("closed", flush=True)
process_stop.close_db = close_db

async def role():
    signal.raise_signal(signal.SIGTERM)
    return 0

sys.exit(process_stop.run_role(role))
"""
    role = await _start(sys.executable, "-c", program)
    try:
        out = await _end(role, [])
    finally:
        _kill_group(role)
    assert "closed" in out and role.returncode == -signal.SIGTERM, out


async def test_a_role_that_blocks_its_loop_while_stopping_still_ends_at_the_limit():
    program = _HEAD + """
process_stop.STOP_LIMIT_S = 1

async def role():
    signal.raise_signal(signal.SIGTERM)
    print("blocked", flush=True)
    time.sleep(600)
    return 0

sys.exit(process_stop.run_role(role))
"""
    role = await _start(sys.executable, "-c", program)
    try:
        out = await _end(role, [])
    finally:
        _kill_group(role)
    assert "blocked" in out and role.returncode == -signal.SIGALRM, out


async def test_a_service_stop_of_a_supervised_role_frees_its_database_locks(app_engine):
    url = app_engine.url.render_as_string(hide_password=False)
    supervisor = await _start(sys.executable, str(_SUPERVISOR), "--", sys.executable, "-c", _LOCKING_ROLE,
                              str(_LOCK_KEY), DATABASE_URL=url)
    seen: list[str] = []
    try:
        await _until(supervisor, "ready", seen)
        await asyncio.sleep(1)  # the sleep is running on the server
        os.killpg(supervisor.pid, signal.SIGTERM)
        out = await _end(supervisor, seen)
    finally:
        _kill_group(supervisor)
    async with app_engine.connect() as other:
        for _ in range(100):  # the server's own limit would free it only after 30 s
            if (await other.execute(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": _LOCK_KEY})).scalar_one():
                return
            await other.rollback()
            await asyncio.sleep(0.1)
    pytest.fail(f"the stopped role still holds its lock\n{out}")
