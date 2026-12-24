"""The scenario worker of ``_worker_chain.py``, stepped by the frame instead of waited for (no fixed sleeps). It
imports nothing of the tests (no conftest, no test egress mode). It is the product's own
``python -m ofo_app.background`` (real process, real ``Worker.run``, real writer task, real store) with three changes of
PACE only:

* it wakes every ``WAKE`` seconds instead of every second;
* the periodic re-read of the strategy list is off; instead the list, the gate memory and the answers are re-read
  (``Worker.rebuild``) each time the stored frame has moved, before that frame is checked (the product re-reads about
  every 10 s, so several times in each market minute);
* after a cycle on the stored frame that left no write queued (and once any strategy was checked at all), the frame's
  number is written to ``OFO_STEPPED_DONE``. The test's ``go_to`` returns when it reads its own frame there, so a row
  that should exist at that frame's check does, and a row that should not was really checked for.
"""
from __future__ import annotations

import os
import pathlib
import sys
from decimal import Decimal

from ofo_app import scenario_mode

WAKE = Decimal("0.02")
NEVER = 3600  # the periodic re-read: far longer than any case
DONE_ENV = "OFO_STEPPED_DONE"


def main() -> int:
    from ofo_app import background  # noqa: PLC0415 - only the worker process needs it
    from ofo_app.db import get_sessionmaker  # noqa: PLC0415

    done = pathlib.Path(os.environ[DONE_ENV])
    held: dict = {"read": None, "worker": None, "scn": None}
    real_parts, real_cycle = background.scenario_worker_parts, background.Worker.cycle

    def parts(scn, session):
        provider, sync = real_parts(scn, session)
        held["scn"] = scn

        async def before_cycle() -> None:
            async with get_sessionmaker()() as db:
                stored = await scenario_mode.read_frame(db, scn.scenario_id)
            if stored != held["read"]:
                await held["worker"].rebuild()  # a raise skips this cycle (``cycle``); the next one tries again
                held["read"] = stored
            await sync()
        return provider, before_cycle

    async def cycle(worker) -> None:
        held["worker"] = worker
        await real_cycle(worker)
        scn = held["scn"]
        queued = worker._pending or any(worker._gate_events.values())
        if worker._checked_body and scn.frame == held["read"] and not queued:
            part = done.with_suffix(".part")
            part.write_text(str(scn.frame))
            part.replace(done)  # never read half-written

    background.WAKE_SECONDS, background.REBUILD_SECONDS = WAKE, NEVER
    background.scenario_worker_parts, background.Worker.cycle = parts, cycle
    return background.main([])


if __name__ == "__main__":
    sys.exit(main())
