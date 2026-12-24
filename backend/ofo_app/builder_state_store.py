"""The builder state kept per user (REQ-154, REQ-138 AC-2; migration 0070): the unsaved strategies ('draft', one row
per subject: 'new' or a saved strategy id) and the display settings ('settings', subject '').

Every query is keyed by ``user_ref``: no function here reads or writes without it. The body is what the route's strict
model wrote; reading it back is judged by the route (an unreadable row is said, never dropped here). A removed draft is
a row with no body (a tombstone). Transaction control stays with the caller.
"""
from __future__ import annotations

import json
from typing import NamedTuple

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

#: page loads whose last counter one row remembers (the newest; a counter starts at the page's clock)
_WRITERS_KEPT = 32

_READ_ONE = text(
    "SELECT body FROM public.user_builder_state WHERE user_ref = :user AND kind = :kind AND subject = :subject "
    "AND body IS NOT NULL"
)
_READ_LATEST = text(
    "SELECT body FROM public.user_builder_state WHERE user_ref = :user AND kind = 'draft' AND body IS NOT NULL "
    "ORDER BY updated_at DESC, subject LIMIT 1"
)
# ONE statement, so the age check and the write cannot be separated by another request
_WRITE_DRAFT = text(
    "INSERT INTO public.user_builder_state AS held (user_ref, kind, subject, body, writers) VALUES "
    "(:user, 'draft', :subject, CAST(:body AS jsonb), "
    "jsonb_build_object(CAST(:writer AS text), CAST(:seq AS bigint))) "
    "ON CONFLICT (user_ref, kind, subject) DO UPDATE SET body = EXCLUDED.body, updated_at = clock_timestamp(), "
    "writers = (SELECT jsonb_object_agg(w.key, w.value) FROM (SELECT key, value FROM "
    "jsonb_each(held.writers || EXCLUDED.writers) ORDER BY CAST(value AS text)::bigint DESC LIMIT :kept) AS w) "
    "WHERE COALESCE(CAST(held.writers ->> CAST(:writer AS text) AS bigint), 0) < CAST(:seq AS bigint)"
)
_WRITE_SETTINGS = text(
    "INSERT INTO public.user_builder_state (user_ref, kind, subject, body) VALUES "
    "(:user, 'settings', '', CAST(:body AS jsonb)) "
    "ON CONFLICT (user_ref, kind, subject) DO UPDATE SET body = EXCLUDED.body, updated_at = clock_timestamp()"
)


class Stamp(NamedTuple):
    """Who sent a write (one page load) and that page's increasing counter."""

    writer: str
    seq: int


def _user(user_ref: object) -> str:
    if not isinstance(user_ref, str) or not user_ref.strip():
        raise ValueError("a builder state read or write needs the user it belongs to")
    return user_ref


def _dumps(body: dict[str, object]) -> str:
    return json.dumps(body, allow_nan=False)


async def read_draft(db: AsyncSession, user_ref: str, subject: str | None) -> tuple[bool, object]:
    """(a draft is stored, its body as parsed JSON): the subject's, or with no subject the one written last."""
    if subject is None:
        found = await db.execute(_READ_LATEST, {"user": _user(user_ref)})
    else:
        found = await db.execute(_READ_ONE, {"user": _user(user_ref), "kind": "draft", "subject": subject})
    row = found.first()
    return (False, None) if row is None else (True, row.body)


async def write_draft(db: AsyncSession, user_ref: str, subject: str, body: dict[str, object] | None,
                      *, stamp: Stamp) -> None:
    """Keep the subject's draft (``body`` None removes it). Nothing changes when the stamp's counter is not newer than
    the last write this row holds from the same writer."""
    await db.execute(_WRITE_DRAFT, {"user": _user(user_ref), "subject": subject,
                                    "body": None if body is None else _dumps(body),
                                    "writer": stamp.writer, "seq": stamp.seq, "kept": _WRITERS_KEPT})


async def read_settings(db: AsyncSession, user_ref: str) -> tuple[bool, object]:
    row = (await db.execute(_READ_ONE, {"user": _user(user_ref), "kind": "settings", "subject": ""})).first()
    return (False, None) if row is None else (True, row.body)


async def write_settings(db: AsyncSession, user_ref: str, body: dict[str, object]) -> None:
    await db.execute(_WRITE_SETTINGS, {"user": _user(user_ref), "body": _dumps(body)})
