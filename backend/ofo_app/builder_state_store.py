"""The builder state kept per user (REQ-154, REQ-138 AC-2; migration 0070): the one unsaved NEW strategy ('draft') and
the display settings ('settings'). A saved, paper or real trade has no kept copy (ADR-339 (4)).

The kept copy has an identity (``copy_id``) and a ``version`` that grows with every change. A write or a removal changes
it only when the sender holds it: the same page load (with a newer counter), or a sender naming the current version
(``holds``); with no copy kept, a sender holding nothing may make one. ``used`` remembers the copies that became a saved
strategy, so one copy never makes two.

Every query is keyed by ``user_ref``: no function here reads or writes without it. The body is what the route's strict
model wrote; reading it back is judged by the route (an unreadable row is said, never dropped here). A removed draft is
a row with no body (a tombstone). Transaction control stays with the caller.
"""
from __future__ import annotations

import json
import uuid
from typing import NamedTuple

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

#: used copies one row remembers (the newest)
_USED_KEPT = 32

_READ = text(
    "SELECT body, copy_id, version, writer, seq, used FROM public.user_builder_state "
    "WHERE user_ref = :user AND kind = :kind"
)
_LOCK = text(
    "SELECT body, copy_id, version, writer, seq, used FROM public.user_builder_state "
    "WHERE user_ref = :user AND kind = 'draft' FOR UPDATE"
)
# ONE statement, so the holder check and the write cannot be separated by another request
_WRITE_DRAFT = text(
    "INSERT INTO public.user_builder_state AS held (user_ref, kind, body, copy_id, version, writer, seq) VALUES "
    "(:user, 'draft', CAST(:body AS jsonb), :copy_id, 1, :writer, :seq) "
    "ON CONFLICT (user_ref, kind) DO UPDATE SET body = EXCLUDED.body, version = held.version + 1, "
    "copy_id = CASE WHEN held.body IS NULL AND EXCLUDED.body IS NOT NULL THEN EXCLUDED.copy_id ELSE held.copy_id END, "
    "writer = EXCLUDED.writer, seq = EXCLUDED.seq, updated_at = clock_timestamp() "
    "WHERE (held.writer = EXCLUDED.writer AND held.seq < EXCLUDED.seq) "
    "OR (held.writer IS DISTINCT FROM EXCLUDED.writer AND (held.version = CAST(:holds AS bigint) "
    "OR (held.body IS NULL AND CAST(:holds AS bigint) = 0 AND EXCLUDED.body IS NOT NULL))) "
    "RETURNING copy_id, version"
)
_CONSUME = text(
    "UPDATE public.user_builder_state SET body = CASE WHEN :remove THEN NULL ELSE body END, "
    "version = version + CASE WHEN :remove THEN 1 ELSE 0 END, "
    "writer = CASE WHEN :remove THEN :writer ELSE writer END, "
    "seq = CASE WHEN :remove THEN GREATEST(COALESCE(seq, 0), CAST(:seq AS bigint)) ELSE seq END, "
    "used = CAST(:used AS jsonb), updated_at = clock_timestamp() WHERE user_ref = :user AND kind = 'draft'"
)
_WRITE_SETTINGS = text(
    "INSERT INTO public.user_builder_state (user_ref, kind, body) VALUES (:user, 'settings', CAST(:body AS jsonb)) "
    "ON CONFLICT (user_ref, kind) DO UPDATE SET body = EXCLUDED.body, updated_at = clock_timestamp()"
)


class Stamp(NamedTuple):
    """Who sent a write (one page load), that page's increasing counter, and the copy version it holds (0: none)."""

    writer: str
    seq: int
    holds: int


class Held(NamedTuple):
    """The draft row: its body (None: removed), identity, version, last writer and counter, and the used copies."""

    body: object
    copy_id: str | None
    version: int
    writer: str | None
    seq: int | None
    used: list


class Saved(NamedTuple):
    """A copy that just became a strategy: the copy, the strategy, who saved it, and whether the row still holds the
    same legs as were saved."""

    copy_id: str
    strategy_id: int
    sender: Stamp
    same_legs: bool


def _user(user_ref: object) -> str:
    if not isinstance(user_ref, str) or not user_ref.strip():
        raise ValueError("a builder state read or write needs the user it belongs to")
    return user_ref


def _dumps(body: object) -> str:
    return json.dumps(body, allow_nan=False)


def _held(row: object) -> Held | None:
    return None if row is None else Held(row.body, row.copy_id, row.version, row.writer, row.seq, row.used)


async def read_draft(db: AsyncSession, user_ref: str) -> Held | None:
    """The draft row, its body as parsed JSON (None where it was removed); None when there was never one."""
    return _held((await db.execute(_READ, {"user": _user(user_ref), "kind": "draft"})).first())


async def lock_draft(db: AsyncSession, user_ref: str) -> Held | None:
    """``read_draft`` with the row locked until the caller's transaction ends."""
    return _held((await db.execute(_LOCK, {"user": _user(user_ref)})).first())


async def write_draft(db: AsyncSession, user_ref: str, body: dict[str, object] | None,
                      *, stamp: Stamp) -> tuple[str | None, int] | None:
    """Keep the draft (``body`` None removes it). (copy_id, version) after the change; None when nothing changed
    because the sender does not hold the copy, or its counter is not newer than its own last write."""
    row = (await db.execute(_WRITE_DRAFT, {
        "user": _user(user_ref), "body": None if body is None else _dumps(body),
        "copy_id": None if body is None else uuid.uuid4().hex,
        "writer": stamp.writer, "seq": stamp.seq, "holds": stamp.holds})).first()
    return None if row is None else (row.copy_id, row.version)


def used_by(held: Held | None, copy_id: str) -> int | None:
    """The strategy this copy became, or None."""
    return next((sid for cid, sid in (held.used if held else []) if cid == copy_id), None)


async def consume(db: AsyncSession, user_ref: str, held: Held, saved: Saved) -> None:
    """Record that a copy became a strategy. It is removed only when the saving page holds it (the same page load, or
    the current version). It is remembered as used when removed, or when what stays is the same legs as were saved; a
    newer copy with other legs stays a strategy of its own. The caller holds ``lock_draft``."""
    if held.copy_id != saved.copy_id:
        return
    sender = saved.sender
    remove = held.body is not None and (held.writer == sender.writer or held.version == sender.holds)
    used = held.used
    if remove or saved.same_legs:
        used = [*(u for u in used if u[0] != saved.copy_id), [saved.copy_id, saved.strategy_id]][-_USED_KEPT:]
    await db.execute(_CONSUME, {"user": _user(user_ref), "remove": remove, "writer": sender.writer, "seq": sender.seq,
                                "used": _dumps(used)})


async def read_settings(db: AsyncSession, user_ref: str) -> tuple[bool, object]:
    row = (await db.execute(_READ, {"user": _user(user_ref), "kind": "settings"})).first()
    return (False, None) if row is None else (True, row.body)


async def write_settings(db: AsyncSession, user_ref: str, body: dict[str, object]) -> None:
    await db.execute(_WRITE_SETTINGS, {"user": _user(user_ref), "body": _dumps(body)})
