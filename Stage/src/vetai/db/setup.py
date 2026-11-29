"""Create roles and the four databases with least privilege. Idempotent; run as the superuser.

vetai_migrator  owns every VetAI database and schema; runs migrations; cannot create roles or databases.
vetai_app       the running service. Table-level grants come from migrations only.
PUBLIC          may not connect to any VetAI database, nor to the default `postgres` and `template1`
                databases (security review item 12).

Role passwords are sent as SQL literals, so the server is configured (docker-compose.yml) never to log
the text of a failing statement.
"""

from __future__ import annotations

from psycopg import sql

from vetai.config import AdminSettings, Database, DbRole
from vetai.db import connect

EXTENSIONS: dict[Database, tuple[str, ...]] = {Database.KNOWLEDGE: ("vector",)}
DEFAULT_DATABASES = ("postgres", "template1")


def ensure_roles(settings: AdminSettings) -> None:
    with connect(settings, "postgres", DbRole.SUPERUSER, autocommit=True) as conn:
        for role in (DbRole.MIGRATOR, DbRole.APP):
            exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role.value,)).fetchone()
            verb = sql.SQL("ALTER") if exists else sql.SQL("CREATE")
            conn.execute(
                sql.SQL(
                    "{} ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                    " PASSWORD {}"
                ).format(
                    verb,
                    sql.Identifier(role.value),
                    sql.Literal(settings.password_for(role).get_secret_value()),
                )
            )


def ensure_databases(settings: AdminSettings) -> None:
    migrator = sql.Identifier(DbRole.MIGRATOR.value)
    app = sql.Identifier(DbRole.APP.value)
    with connect(settings, "postgres", DbRole.SUPERUSER, autocommit=True) as conn:
        for default in DEFAULT_DATABASES:
            conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(default)))
        for database in Database:
            name = sql.Identifier(database.value)
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (database.value,)).fetchone():
                conn.execute(sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8'").format(name, migrator))
            conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(name))
            conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}, {}").format(name, migrator, app))

    for database in Database:
        with connect(settings, database, DbRole.SUPERUSER, autocommit=True) as conn:
            conn.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
            conn.execute(sql.SQL("ALTER SCHEMA public OWNER TO {}").format(migrator))
            conn.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(app))
            for extension in EXTENSIONS.get(database, ()):
                conn.execute(sql.SQL("CREATE EXTENSION IF NOT EXISTS {}").format(sql.Identifier(extension)))


def setup(settings: AdminSettings) -> None:
    ensure_roles(settings)
    ensure_databases(settings)
