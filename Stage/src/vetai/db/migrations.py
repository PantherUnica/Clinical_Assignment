"""Versioned SQL migrations, one folder per database (decision P0-D6).

Layout:  Stage/migrations/<database>/<NNNN>_<name>.up.sql  and  .down.sql
Each migration runs in its own transaction as vetai_migrator and is recorded in schema_migrations.
Going down is refused in production: audit and patient data must never be dropped by a script.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import psycopg

from vetai.config import STAGE_DIR, AdminSettings, Database, DbRole
from vetai.db import connect

MIGRATIONS_DIR = STAGE_DIR / "migrations"
_NAME = re.compile(r"^(\d{4})_([a-z0-9_]+)\.up\.sql$")


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    up: Path
    down: Path


class MigrationError(RuntimeError):
    pass


def discover(database: Database, root: Path = MIGRATIONS_DIR) -> list[Migration]:
    folder = root / database.value
    found: list[Migration] = []
    for path in sorted(folder.glob("*.up.sql")):
        match = _NAME.match(path.name)
        if not match:
            raise MigrationError(f"badly named migration {path.name}")
        down = path.with_name(path.name.replace(".up.sql", ".down.sql"))
        if not down.exists():
            raise MigrationError(f"{path.name} has no matching .down.sql")
        found.append(Migration(int(match.group(1)), match.group(2), path, down))
    if not found:
        # A clean checkout that lost its .sql files must fail loudly, not report "up to date".
        raise MigrationError(f"{database.value}: no migrations found in {folder}")
    versions = [m.version for m in found]
    if versions != list(range(1, len(found) + 1)):
        raise MigrationError(
            f"{database.value}: versions must run 1, 2, 3 ... without gaps, found {versions}"
        )
    return found


def _ensure_table(conn: psycopg.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        " version INTEGER PRIMARY KEY, name TEXT NOT NULL,"
        " applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )


def applied(conn: psycopg.Connection) -> list[int]:
    _ensure_table(conn)
    return [row[0] for row in conn.execute("SELECT version FROM schema_migrations ORDER BY version")]


def upgrade(
    settings: AdminSettings, database: Database, root: Path = MIGRATIONS_DIR, *, dbname: str | None = None
) -> list[int]:
    """Apply every pending migration. Returns the versions applied.

    `dbname` points the migrations for `database` at another database (tests use scratch databases).
    """
    done: list[int] = []
    with connect(settings, dbname or database, DbRole.MIGRATOR) as conn:
        current = set(applied(conn))
        conn.commit()
        for migration in discover(database, root):
            if migration.version in current:
                continue
            with conn.transaction():
                conn.execute(migration.up.read_text(encoding="utf-8").encode("utf-8"))
                conn.execute(
                    "INSERT INTO schema_migrations (version, name) VALUES (%s, %s)",
                    (migration.version, migration.name),
                )
            done.append(migration.version)
    return done


def downgrade(
    settings: AdminSettings,
    database: Database,
    target: int = 0,
    root: Path = MIGRATIONS_DIR,
    *,
    dbname: str | None = None,
) -> list[int]:
    """Undo migrations above `target`, newest first. Refused in production."""
    if settings.environment == "production":
        raise MigrationError("downgrade is refused in production")
    undone: list[int] = []
    by_version = {m.version: m for m in discover(database, root)}
    with connect(settings, dbname or database, DbRole.MIGRATOR) as conn:
        for version in sorted(applied(conn), reverse=True):
            if version <= target:
                break
            with conn.transaction():
                conn.execute(by_version[version].down.read_text(encoding="utf-8").encode("utf-8"))
                conn.execute("DELETE FROM schema_migrations WHERE version = %s", (version,))
            undone.append(version)
    return undone


def status(settings: AdminSettings) -> dict[str, tuple[list[int], list[int]]]:
    """Per database: (applied versions, available versions)."""
    out: dict[str, tuple[list[int], list[int]]] = {}
    for database in Database:
        with connect(settings, database, DbRole.MIGRATOR) as conn:
            out[database.value] = (applied(conn), [m.version for m in discover(database)])
            conn.commit()
    return out
