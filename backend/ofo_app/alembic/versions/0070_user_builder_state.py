"""The builder state kept per user: the unsaved strategy and the display settings (REQ-154 issue 751, REQ-138 AC-2
issue 750; ADR-329, ADR-330 (34), ADR-339 PROPOSED).

Spec basis: REQ-154 AC-2 ("The unsaved strategy is stored on the server for the signed-in user, in the same store family
as the REQ-138 settings"); AC-3 ("Live prices are never stored": the body is the route's strict whitelist); REQ-138 AC-2
("Settings are saved on the server for the signed-in user"); ADR-048 (the limited application role).

Copy from: 0059 (the module shape and the column grants).

Changes (owner-run, one transaction; ADDITIVE: ONE new table, no existing table, column, row or function changed):
- public.user_builder_state: (user_ref, kind 'draft'|'settings') is the key, so a user holds one unsaved new strategy
  and one settings row; body JSONB, NULL for a removed draft (a tombstone, so a late write cannot bring it back);
  copy_id and version (which copy, and how many changes: a write must hold them); writer and seq (the last page load
  to write and its counter); used JSONB (copies that became a saved strategy); updated_at from the database clock.
- Grants to the application role: SELECT; INSERT on user_ref, kind, body, copy_id, version, writer, seq; UPDATE on
  body, copy_id, version, writer, seq, used, updated_at (never the key). No DELETE, no TRUNCATE.
- The allow-list function is NOT changed (as 0059 and 0061: the table holds no record of an order or of money).
- downgrade: drops the table (an unsaved strategy and a display choice; no saved strategy or order is touched).

Numbers 0066, 0068 and 0069 are taken by other branches; whoever merges second re-points down_revision. It chains onto
0067 (main, ADR-330 (70)).

Old-code compatibility: additive. Old code never reads the table. Deploy order: migrate first; new code on an
un-migrated database fails only the builder-state reads and writes (the builder says the strategy was not restored).

Revision ID: 0070_user_builder_state
Revises: 0067_real_stop_alert_kind
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from alembic import op

revision = "0070_user_builder_state"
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


_BASE = _load("0009_minute_history.py", "ofo_migration_0009_for_0070")._BASE

TABLE = "public.user_builder_state"
INSERT_COLUMNS = ("user_ref", "kind", "body", "copy_id", "version", "writer", "seq")
UPDATE_COLUMNS = ("body", "copy_id", "version", "writer", "seq", "used", "updated_at")


def upgrade() -> None:
    role = _BASE._app_role()
    allowlist = _BASE.ALLOWLIST_FUNCTION
    op.execute(f"SELECT {allowlist}('{role}', 'pre')")
    op.execute(
        f"""
        CREATE TABLE {TABLE} (
            user_ref   TEXT        NOT NULL CHECK (user_ref <> '' AND length(user_ref) <= 200),
            kind       TEXT        NOT NULL CHECK (kind IN ('draft', 'settings')),
            body       JSONB,
            copy_id    TEXT,
            version    BIGINT      NOT NULL DEFAULT 1,
            writer     TEXT,
            seq        BIGINT,
            used       JSONB       NOT NULL DEFAULT '[]'::jsonb,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (user_ref, kind),
            CHECK (kind = 'draft' OR body IS NOT NULL)
        )
        """
    )
    op.execute(f"REVOKE ALL ON TABLE {TABLE} FROM PUBLIC")
    op.execute(f'REVOKE ALL ON TABLE {TABLE} FROM "{role}"')
    op.execute(f'GRANT SELECT ON TABLE {TABLE} TO "{role}"')
    op.execute(f'GRANT INSERT ({", ".join(INSERT_COLUMNS)}) ON TABLE {TABLE} TO "{role}"')
    op.execute(f'GRANT UPDATE ({", ".join(UPDATE_COLUMNS)}) ON TABLE {TABLE} TO "{role}"')
    op.execute(f"SELECT {allowlist}('{role}', 'post')")


def downgrade() -> None:
    op.execute(f"DROP TABLE {TABLE}")
