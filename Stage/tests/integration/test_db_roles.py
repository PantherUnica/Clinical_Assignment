"""Least privilege, proven: every forbidden action is refused by the database (DP-003, DP-004, ADR-002)."""

from __future__ import annotations

import uuid

import psycopg
import pytest

from vetai.config import AdminSettings, Database, DbRole
from vetai.db import connect

pytestmark = [pytest.mark.integration, pytest.mark.safety]


def refused(settings: AdminSettings, database: Database, statement: str) -> bool:
    with connect(settings, database, DbRole.APP) as conn:
        try:
            conn.execute(statement)
        except psycopg.errors.InsufficientPrivilege:
            return True
        except psycopg.errors.RaiseException as exc:  # append-only trigger
            return "append-only" in str(exc)
        return False


def test_app_can_read_every_database(settings: AdminSettings) -> None:
    for database in Database:
        with connect(settings, database, DbRole.APP) as conn:
            assert conn.execute("SELECT 1").fetchone() == (1,)


def test_app_cannot_write_knowledge(settings: AdminSettings) -> None:
    assert refused(
        settings,
        Database.KNOWLEDGE,
        "INSERT INTO knowledge_source (source_id, kind, title) VALUES ('x', 'book', 'y')",
    )
    assert refused(settings, Database.KNOWLEDGE, "DELETE FROM knowledge_source")


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_event SET stage = 'forged'",
        "DELETE FROM audit_event",
        "TRUNCATE audit_event",
        "DROP TABLE audit_event",
        "ALTER TABLE audit_event DISABLE TRIGGER USER",
    ],
)
def test_app_cannot_change_audit(settings: AdminSettings, statement: str) -> None:
    assert refused(settings, Database.AUDIT, statement)


@pytest.mark.parametrize("database", list(Database))
def test_app_cannot_create_tables(settings: AdminSettings, database: Database) -> None:
    assert refused(settings, database, "CREATE TABLE sneaky (id int)")


def test_app_can_read_and_write_patient_and_agent_state(settings: AdminSettings) -> None:
    case_id, run_id = uuid.uuid4(), uuid.uuid4()
    with connect(settings, Database.PATIENT, DbRole.APP) as conn:
        conn.execute("INSERT INTO case_context (case_id, species) VALUES (%s, 'cat')", (case_id,))
        conn.execute("DELETE FROM case_context WHERE case_id = %s", (case_id,))
    with connect(settings, Database.AGENT_STATE, DbRole.APP) as conn:
        conn.execute(
            "INSERT INTO dat_run (run_id, trace_id, status) VALUES (%s, %s, 'dispatched')",
            (run_id, uuid.uuid4()),
        )
        conn.execute("DELETE FROM dat_run WHERE run_id = %s", (run_id,))


def test_patient_species_is_constrained(settings: AdminSettings) -> None:
    with (
        connect(settings, Database.PATIENT, DbRole.APP) as conn,
        pytest.raises(psycopg.errors.CheckViolation),
    ):
        conn.execute("INSERT INTO case_context (case_id, species) VALUES (%s, 'horse')", (uuid.uuid4(),))


def test_public_cannot_connect_and_roles_are_not_privileged(settings: AdminSettings) -> None:
    with connect(settings, "postgres", DbRole.SUPERUSER) as conn:
        for database in Database:
            row = conn.execute(
                "SELECT has_database_privilege('public', %s, 'CONNECT')", (database.value,)
            ).fetchone()
            assert row == (False,), database
        for role in (DbRole.APP, DbRole.MIGRATOR):
            row = conn.execute(
                "SELECT rolsuper, rolcreatedb, rolcreaterole, rolbypassrls FROM pg_roles WHERE rolname = %s",
                (role.value,),
            ).fetchone()
            assert row == (False, False, False, False), role


def test_app_cannot_read_other_roles_password_hashes(settings: AdminSettings) -> None:
    with (
        connect(settings, Database.AUDIT, DbRole.APP) as conn,
        pytest.raises(psycopg.errors.InsufficientPrivilege),
    ):
        conn.execute("SELECT rolpassword FROM pg_authid")
