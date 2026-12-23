"""Sends the limiter's 429 burst alert through the Notifier client (REQ-118 AC-6, issue #521; ADR-286).

``ofo.broker.rate_limit`` calls ``send`` synchronously, from the event loop or from a worker thread, in the middle of
a Kite read. So the send runs on its own short-lived thread: the read never waits for it and never sees its failure
(``notifier.notify`` logs every answer but ``sent``). The API app and the background worker install this at start-up.
The hand-run commands that also call Kite (``history_finalize``, the one-shot ``catalogue_load``) do not: a burst there
is only logged, as "alert NOT sent".
"""
from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Mapping

from ofo.broker import rate_limit

from ofo_app import notifier

log = logging.getLogger("ofo_app.rate_limit_alert")


class NotifierSender:
    """The limiter's ``Notifier``. True means handed over; the client logs what happened to it."""

    def send(self, payload: Mapping[str, str]) -> bool:
        threading.Thread(target=_deliver, args=(dict(payload),), name="kite-429-alert", daemon=True).start()
        return True


def _deliver(payload: Mapping[str, str]) -> None:
    try:
        asyncio.run(notifier.notify(payload["severity"], payload["title"], payload["body"], type=payload["type"],
                                    dedupe_key=payload["dedupeKey"]))
    except Exception as exc:  # noqa: BLE001 - e.g. unreadable settings; the type only
        log.warning("alert not sent: %s", type(exc).__name__)


def install() -> None:
    """Give the process's one limiter the real sender."""
    rate_limit.install_notifier(NotifierSender())
    try:
        notifier.warn_if_guard_mismatch()
    except ValueError as exc:  # settings unreadable: each send then says so; start-up is never stopped by an alert
        log.warning("alert settings could not be read: %s", type(exc).__name__)
