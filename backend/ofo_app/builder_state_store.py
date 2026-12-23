"""The builder state kept per user (REQ-154, REQ-138 AC-2; migration 0070): the unsaved strategy ('draft') and the
display settings ('settings'), one row each per user.

Every query is keyed by ``user_ref``: no function here reads or writes without it. The body is what the route's strict
model wrote; reading it back is judged by the route (an unreadable row is said, never dropped here). Transaction control
stays with the caller.
"""
from __future__ import annotations

import json
from typing import Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

Kind = Literal["draft", "settings"]

_READ = text("SELECT body FROM public.user_builder_state WHERE user_ref = :user AND kind = :kind")
_WRITE = text(
    "INSERT INTO public.user_builder_state (user_ref, kind, body) VALUES (:user, :kind, CAST(:body AS jsonb)) "
    "ON CONFLICT (user_ref, kind) DO UPDATE SET body = EXCLUDED.body, updated_at = clock_timestamp()"
)
_DELETE = text("DELETE FROM public.user_builder_state WHERE user_ref = :user AND kind = :kind")


def _user(user_ref: object) -> str:
    if not isinstance(user_ref, str) or not user_ref.strip():
        raise ValueError("a builder state read or write needs the user it belongs to")
    return user_ref


async def read(db: AsyncSession, user_ref: str, kind: Kind) -> tuple[bool, object]:
    """(a row is stored, its body as parsed JSON)."""
    row = (await db.execute(_READ, {"user": _user(user_ref), "kind": kind})).first()
    return (False, None) if row is None else (True, row.body)


async def write(db: AsyncSession, user_ref: str, kind: Kind, body: dict[str, object]) -> None:
    await db.execute(_WRITE, {"user": _user(user_ref), "kind": kind, "body": json.dumps(body, allow_nan=False)})


async def delete(db: AsyncSession, user_ref: str, kind: Kind) -> None:
    await db.execute(_DELETE, {"user": _user(user_ref), "kind": kind})
