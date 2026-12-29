"""A leg stop on a sold option may also close its wing (ADR-257; defaults ADR-345, proposed).

Changes (owner-run, one transaction; ADDITIVE: every existing row reads false = the sold leg only, as before):
- public.paper_triggers.close_wing BOOLEAN NOT NULL DEFAULT false (written once: the 0029 UPDATE grant is only
  fired_at and cancelled_at).
- Grants: the application role also gets column INSERT on close_wing.
- public.ofo_assert_app_role_allowlist: the chain text with block 22's INSERT column set widened (fails closed when
  0029's check is not in the chain exactly once).
Old-code compatibility: old code never names the column and gets false.
downgrade: refuses while an armed stop asks for its wing (it would silently close the sold leg only).

Revision ID: 0071_stop_close_wing
Revises: 0067_real_stop_alert_kind
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from alembic import op

revision = "0071_stop_close_wing"
down_revision = "0067_real_stop_alert_kind"
branch_labels = None
depends_on = None


def _load(filename: str, name: str):
    path = Path(__file__).with_name(filename)
    found = importlib.util.spec_from_file_location(name, path)
    if found is None or found.loader is None:
        raise RuntimeError(f"cannot load the migration {path}")
    module = importlib.util.module_from_spec(found)
    found.loader.exec_module(module)
    return module


_M29 = _load("0029_paper_triggers.py", "ofo_migration_0029_for_0071")
_M63 = _load("0063_basket_facts_spot_at.py", "ofo_migration_0063_for_0071")  # the newest holder of the chain text
_BASE = _M63._BASE

TABLE = _M29.TRIGGERS
COLUMN = "close_wing"
NEW_COLUMNS = (*_M29.TRIGGER_INSERT_COLUMNS, COLUMN)


def _insert_check(columns: tuple[str, ...]) -> str:
    return _M29._M16._M3._columns_exactly(TABLE, "paper_triggers", "INSERT", columns)


def previous_allowlist_sql() -> str:
    return _M63.extended_allowlist_sql()


def extended_allowlist_sql() -> str:
    previous = previous_allowlist_sql()
    old, new = _insert_check(_M29.TRIGGER_INSERT_COLUMNS), _insert_check(NEW_COLUMNS)
    if previous.count(old) != 1 or new in previous:
        raise RuntimeError("previous allowlist SQL changed shape: cannot add the close_wing column check safely")
    return previous.replace(old, new, 1)


def _install(allowlist_sql: str) -> None:
    role = _BASE._app_role()
    allowlist = _BASE.ALLOWLIST_FUNCTION
    op.execute(allowlist_sql)
    op.execute(f"REVOKE ALL ON FUNCTION {allowlist}(TEXT, TEXT) FROM PUBLIC")
    op.execute(f"SELECT {allowlist}('{role}', 'post')")


def upgrade() -> None:
    role = _BASE._app_role()
    op.execute(f"SELECT {_BASE.ALLOWLIST_FUNCTION}('{role}', 'pre')")
    op.execute(f"ALTER TABLE {TABLE} ADD COLUMN {COLUMN} BOOLEAN NOT NULL DEFAULT false")
    op.execute(f'GRANT INSERT ({COLUMN}) ON TABLE {TABLE} TO "{role}"')
    _install(extended_allowlist_sql())


def downgrade() -> None:
    op.execute(
        f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM {TABLE} WHERE {COLUMN} AND fired_at IS NULL "  # noqa: S608
        f"AND cancelled_at IS NULL) THEN RAISE EXCEPTION '0071 downgrade refused: armed stops close a wing'; "
        "END IF; END $$")
    op.execute(f"ALTER TABLE {TABLE} DROP COLUMN {COLUMN}")  # the column grant goes with the column
    _install(previous_allowlist_sql())
