"""The builder state kept per user: the unsaved strategy and the display settings (REQ-154 issue 751, REQ-138 AC-2
issue 750; ADR-329, ADR-330 (34), ADR-339 PROPOSED).

Spec basis: REQ-154 AC-2 ("The unsaved strategy is stored on the server for the signed-in user, in the same store family
as the REQ-138 settings"); AC-3 ("Live prices are never stored": the body is the route's strict whitelist); REQ-138 AC-2
("Settings are saved on the server for the signed-in user"); ADR-048 (the limited application role).

Copy from: 0059 (the module shape and the column grants).

Changes (owner-run, one transaction; ADDITIVE: ONE new table, no existing table, column, row or function changed):
- public.user_builder_state: (user_ref, kind 'draft'|'settings') is the key, so a user holds one unsaved
strategy and one
  settings row; body JSONB; updated_at from the database clock.
- Grants to the application role: SELECT; INSERT on user_ref, kind, body; UPDATE on body, updated_at (never the key);
  DELETE (Save, Clear all and Leave end the unsaved strategy). No TRUNCATE.
- The allow-list function is NOT changed (as 0059 and 0061: the table holds no record of an order or of money).
- downgrade: drops the table (an unsaved strategy and a display choice; no saved strategy or order is touched).

Numbers 0066 to 0069 are taken by other branches; whoever merges second re-points down_revision.

Old-code compatibility: additive. Old code never reads the table. Deploy order: migrate first; new code on an
un-migrated database fails only the builder-state reads and writes (the builder says the strategy was not restored).

Revision ID: 0070_user_builder_state
Revises: 0065_position_tags
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from alembic import op

revision = "0070_user_builder_state"
down_revision = "0065_position_tags"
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
INSERT_COLUMNS = ("user_ref", "kind", "body")
UPDATE_COLUMNS = ("body", "updated_at")


def upgrade() -> None:
    role = _BASE._app_role()
    allowlist = _BASE.ALLOWLIST_FUNCTION
    op.execute(f"SELECT {allowlist}('{role}', 'pre')")
    op.execute(
        f"""
        CREATE TABLE {TABLE} (
            user_ref   TEXT        NOT NULL CHECK (user_ref <> '' AND length(user_ref) <= 200),
            kind       TEXT        NOT NULL CHECK (kind IN ('draft', 'settings')),
            body       JSONB       NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (user_ref, kind)
        )
        """
    )
    op.execute(f"REVOKE ALL ON TABLE {TABLE} FROM PUBLIC")
    op.execute(f'REVOKE ALL ON TABLE {TABLE} FROM "{role}"')
    op.execute(f'GRANT SELECT, DELETE ON TABLE {TABLE} TO "{role}"')
    op.execute(f'GRANT INSERT ({", ".join(INSERT_COLUMNS)}) ON TABLE {TABLE} TO "{role}"')
    op.execute(f'GRANT UPDATE ({", ".join(UPDATE_COLUMNS)}) ON TABLE {TABLE} TO "{role}"')
    op.execute(f"SELECT {allowlist}('{role}', 'post')")


def downgrade() -> None:
    op.execute(f"DROP TABLE {TABLE}")
