"""Database access. Four separated databases, three roles (ADR-002). See ground.md in this folder."""

from __future__ import annotations

import psycopg
from psycopg.conninfo import make_conninfo

from vetai.config import Database, DbRole, Settings


def connect(
    settings: Settings, database: Database | str, role: DbRole, *, autocommit: bool = False
) -> psycopg.Connection:
    """Open a connection as one role to one database. Callers close it (use `with`)."""
    return psycopg.connect(make_conninfo("", **settings.conninfo(database, role)), autocommit=autocommit)


__all__ = ["connect"]
