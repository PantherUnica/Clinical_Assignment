"""Integration fixtures: the real local Postgres (docker compose up).

If the database is unreachable, integration tests are skipped, unless VETAI_REQUIRE_DB=1 (set by
scripts/check.ps1), in which case they fail. Destructive tests run in scratch databases that are
created and dropped here, never in the four real databases.
"""

from __future__ import annotations

import contextlib
import os
import uuid
from collections.abc import Callable, Iterator

import psycopg
import pytest
from psycopg import sql

from vetai.config import AdminSettings, DbRole, get_admin_settings
from vetai.db import connect


@pytest.fixture(scope="session")
def settings() -> AdminSettings:
    try:
        settings = get_admin_settings()
        with connect(settings, "postgres", DbRole.SUPERUSER) as conn:
            conn.execute("SELECT 1")
    except Exception as exc:  # noqa: BLE001  any failure here means "no database available"
        message = f"local Postgres not available ({type(exc).__name__}); run docker compose up -d"
        if os.environ.get("VETAI_REQUIRE_DB") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return settings


@pytest.fixture
def scratch_db(settings: AdminSettings) -> Iterator[Callable[[], str]]:
    """Factory for empty databases owned by vetai_migrator, set up like the real ones; dropped afterwards."""
    created: list[str] = []

    def make() -> str:
        name = f"vetai_it_{uuid.uuid4().hex[:10]}"
        with connect(settings, "postgres", DbRole.SUPERUSER, autocommit=True) as conn:
            conn.execute(
                sql.SQL("CREATE DATABASE {} OWNER {}").format(
                    sql.Identifier(name), sql.Identifier(DbRole.MIGRATOR.value)
                )
            )
            conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(name)))
            conn.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}, {}").format(
                    sql.Identifier(name),
                    sql.Identifier(DbRole.MIGRATOR.value),
                    sql.Identifier(DbRole.APP.value),
                )
            )
        with connect(settings, name, DbRole.SUPERUSER, autocommit=True) as conn:
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")  # as setup does for vetai_knowledge
            conn.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
            conn.execute(
                sql.SQL("ALTER SCHEMA public OWNER TO {}").format(sql.Identifier(DbRole.MIGRATOR.value))
            )
            conn.execute(
                sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(DbRole.APP.value))
            )
        created.append(name)
        return name

    yield make

    with connect(settings, "postgres", DbRole.SUPERUSER, autocommit=True) as conn:
        for name in created:
            # Best-effort cleanup: a leftover scratch database is harmless and named vetai_it_*.
            with contextlib.suppress(psycopg.Error):
                conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
