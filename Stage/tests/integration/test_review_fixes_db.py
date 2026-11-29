"""Database-side review fixes, proven on real Postgres (items 2, 6, 8, 11, 12). Scratch databases only."""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
import pytest

import backup  # scripts/backup.py
from vetai.audit import GENESIS_HASH, AuditUnavailableError, PostgresAuditSink, make_record
from vetai.audit.chain import AuditRecord, sha256
from vetai.bundle import BUNDLE
from vetai.config import AdminSettings, Database, DbRole
from vetai.db import connect, migrations

pytestmark = [pytest.mark.integration, pytest.mark.safety]


@pytest.fixture
def audit_db(settings: AdminSettings, scratch_db: Callable[[], str]) -> str:
    name = scratch_db()
    migrations.upgrade(settings, Database.AUDIT, dbname=name)
    return name


def _insert_on(conn: psycopg.Connection, record: AuditRecord) -> None:
    conn.execute(
        "INSERT INTO audit_event (trace_id, seq, stage, recorded_at, body, prev_hash, hash)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (
            record.trace_id,
            record.seq,
            record.stage,
            record.recorded_at,
            record.body,
            record.prev_hash,
            record.hash,
        ),
    )


def _insert(settings: AdminSettings, dbname: str, record: AuditRecord, role: DbRole = DbRole.APP) -> None:
    with connect(settings, dbname, role) as conn:
        _insert_on(conn, record)


def _record(
    prev: str = GENESIS_HASH, seq: int = 0, trace: uuid.UUID | None = None, at: datetime | None = None
) -> AuditRecord:
    return make_record(
        trace_id=trace or uuid.uuid4(),
        seq=seq,
        stage="s",
        recorded_at=at or datetime.now(UTC),
        payload={"x": 1},
        bundle=BUNDLE,
        prev_hash=prev,
    )


def _stages(settings: AdminSettings, dbname: str) -> list[str]:
    with connect(settings, dbname, DbRole.SUPERUSER) as conn:
        return [r[0] for r in conn.execute("SELECT stage FROM audit_event ORDER BY event_id").fetchall()]


# --- item 2: the database checks every insert ---------------------------------------------------


def test_valid_first_event_is_accepted(settings: AdminSettings, audit_db: str) -> None:
    _insert(settings, audit_db, _record())


@pytest.mark.parametrize(
    "forge",
    [
        "wrong_hash",
        "wrong_prev",
        "column_differs",
        "seq_gap",
    ],
)
def test_forged_inserts_are_refused_by_the_database(
    settings: AdminSettings, audit_db: str, forge: str
) -> None:
    first = _record()
    _insert(settings, audit_db, first)
    good = _record(prev=first.hash)
    forged = {
        "wrong_hash": AuditRecord(
            good.trace_id,
            good.seq,
            good.stage,
            good.recorded_at,
            good.body,
            good.prev_hash,
            sha256("something else"),
        ),
        "wrong_prev": _record(prev=GENESIS_HASH),
        "column_differs": AuditRecord(
            good.trace_id, good.seq, "forged_stage", good.recorded_at, good.body, good.prev_hash, good.hash
        ),
        "seq_gap": _record(prev=first.hash, seq=3),
    }[forge]
    with pytest.raises(psycopg.errors.RaiseException):
        _insert(settings, audit_db, forged)


def test_a_fork_is_refused(settings: AdminSettings, audit_db: str) -> None:
    first = _record()
    _insert(settings, audit_db, first)
    _insert(settings, audit_db, _record(prev=first.hash))
    with pytest.raises(psycopg.errors.RaiseException):
        _insert(settings, audit_db, _record(prev=first.hash))  # a second child of the same event


def test_an_event_earlier_than_the_last_is_refused(settings: AdminSettings, audit_db: str) -> None:
    """Re-review gap: the database-side time-order check, on its own (hash, link and seq all valid)."""
    first = _record()
    _insert(settings, audit_db, first)
    earlier = _record(prev=first.hash, at=first.recorded_at - timedelta(hours=1))
    with pytest.raises(psycopg.errors.RaiseException, match="earlier than the last event"):
        _insert(settings, audit_db, earlier)


def test_unique_prev_hash_stops_a_fork_even_with_triggers_off(settings: AdminSettings, audit_db: str) -> None:
    """Re-review gap: the UNIQUE(prev_hash) constraint on its own. Triggers are switched off for this
    superuser session, so only the constraint stands between the two events."""
    with connect(settings, audit_db, DbRole.SUPERUSER) as conn:
        conn.execute("SET session_replication_role = replica")
        _insert_on(conn, _record())
        with pytest.raises(psycopg.errors.UniqueViolation):
            _insert_on(conn, _record())  # same predecessor (the genesis hash)


def test_nul_in_a_payload_fails_closed_and_writes_nothing(settings: AdminSettings, audit_db: str) -> None:
    """Re-review note: Postgres text cannot hold NUL. Such a payload must block, never half-write."""
    sink = PostgresAuditSink(settings, BUNDLE, dbname=audit_db)
    with pytest.raises(AuditUnavailableError):
        sink.record(uuid.uuid4(), "s", {"text": "a\x00b"})
    assert _stages(settings, audit_db) == []


@pytest.mark.parametrize(
    "statement", ["UPDATE audit_event SET stage = 'x'", "DELETE FROM audit_event", "TRUNCATE audit_event"]
)
def test_append_only_triggers_stop_the_table_owner(
    settings: AdminSettings, audit_db: str, statement: str
) -> None:
    """Review item 11: the app is stopped by privileges first; this proves the triggers themselves work."""
    _insert(settings, audit_db, _record())
    with (
        connect(settings, audit_db, DbRole.MIGRATOR) as conn,
        pytest.raises(psycopg.errors.RaiseException, match="append-only"),
    ):
        conn.execute(statement)


# --- item 8: a stuck lock gives a fast, clean failure ---------------------------------------------


def test_stuck_chain_lock_times_out_instead_of_hanging(settings: AdminSettings, audit_db: str) -> None:
    holding = threading.Event()
    release = threading.Event()

    def hold() -> None:
        with connect(settings, audit_db, DbRole.MIGRATOR) as conn:
            conn.execute("SELECT pg_advisory_lock(7420001)")
            holding.set()
            release.wait(30)
            conn.execute("SELECT pg_advisory_unlock(7420001)")

    thread = threading.Thread(target=hold)
    thread.start()
    try:
        assert holding.wait(10)
        fast = settings.model_copy(update={"db_lock_timeout_ms": 500})
        started = time.perf_counter()
        with pytest.raises(AuditUnavailableError):
            PostgresAuditSink(fast, BUNDLE, dbname=audit_db).record(uuid.uuid4(), "s", {})
        assert time.perf_counter() - started < 5
    finally:
        release.set()
        thread.join()


# --- item 12: default databases and temp tables ------------------------------------------------------


@pytest.mark.parametrize("dbname", ["postgres", "template1"])
def test_app_cannot_connect_to_default_databases(settings: AdminSettings, dbname: str) -> None:
    with pytest.raises(psycopg.OperationalError, match="permission denied"):
        connect(settings, dbname, DbRole.APP).close()


@pytest.mark.parametrize("database", list(Database))
def test_app_cannot_create_temp_tables(settings: AdminSettings, database: Database) -> None:
    with connect(settings, database, DbRole.APP) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute("CREATE TEMP TABLE sneaky (id int)")


# --- item 6: restore guard rails -----------------------------------------------------------------------


@pytest.fixture
def audit_backup(settings: AdminSettings, audit_db: str, tmp_path: Path) -> Iterator[tuple[Path, str]]:
    PostgresAuditSink(settings, BUNDLE, dbname=audit_db).record(uuid.uuid4(), "s", {})
    yield backup.create(settings, root=tmp_path, databases=[audit_db]), audit_db


@pytest.mark.parametrize("target", ["vetai_patient", "postgres", "host=evil dbname=x", "vetai_it_x; drop"])
def test_restore_refuses_unsafe_targets(
    settings: AdminSettings, audit_backup: tuple[Path, str], target: str
) -> None:
    folder, source = audit_backup
    with pytest.raises(backup.BackupError):
        backup.restore(settings, folder, source, into=target, force=True)


def test_restore_over_live_audit_needs_explicit_flag(settings: AdminSettings, tmp_path: Path) -> None:
    folder = tmp_path / "b"
    folder.mkdir()
    (folder / "manifest.json").write_text('{"databases": {}}', encoding="utf-8")
    with pytest.raises(backup.BackupError, match="replace-audit"):
        backup.restore(settings, folder, Database.AUDIT.value, force=True)


def test_restore_refuses_a_manifest_pointing_elsewhere(
    settings: AdminSettings, audit_backup: tuple[Path, str], scratch_db: Callable[[], str]
) -> None:
    folder, source = audit_backup
    manifest = folder / "manifest.json"
    manifest.write_text(
        manifest.read_text(encoding="utf-8").replace(f"{source}.dump", "../../evil.dump"), encoding="utf-8"
    )
    with pytest.raises(backup.BackupError, match="unexpected dump file"):
        backup.restore(settings, folder, source, into=scratch_db())


def test_restore_into_a_missing_database_gives_a_clean_error(
    settings: AdminSettings, audit_backup: tuple[Path, str]
) -> None:
    folder, source = audit_backup
    with pytest.raises(backup.BackupError, match="create the database first"):
        backup.restore(settings, folder, source, into="vetai_restore_missing_db_for_test")


def _check_databases(settings: AdminSettings) -> list[str]:
    with connect(settings, "postgres", DbRole.SUPERUSER) as conn:
        rows = conn.execute(
            "SELECT datname FROM pg_database WHERE datname LIKE 'vetai\\_restore\\_check\\_%'"
        ).fetchall()
    return [r[0] for r in rows]


def test_a_tampered_dump_is_refused_before_the_target_is_touched(
    settings: AdminSettings, audit_db: str, scratch_db: Callable[[], str], tmp_path: Path
) -> None:
    """Re-review item 6: the chain is checked in a throwaway database first, so a bad dump never
    replaces data that is already there."""
    sink = PostgresAuditSink(settings, BUNDLE, dbname=audit_db)
    sink.record(uuid.uuid4(), "s", {})
    sink.record(uuid.uuid4(), "s", {})
    with connect(settings, audit_db, DbRole.SUPERUSER) as conn:
        conn.execute("SET session_replication_role = replica")  # a superuser forging history
        conn.execute(
            "UPDATE audit_event SET stage = 'tampered'"
            " WHERE event_id = (SELECT min(event_id) FROM audit_event)"
        )
    folder = backup.create(settings, root=tmp_path, databases=[audit_db])

    target = scratch_db()
    migrations.upgrade(settings, Database.AUDIT, dbname=target)
    PostgresAuditSink(settings, BUNDLE, dbname=target).record(uuid.uuid4(), "kept", {})

    with pytest.raises(backup.BackupError, match="chain is broken"):
        backup.restore(settings, folder, audit_db, into=target, force=True)
    assert _stages(settings, target) == ["kept"]  # the target was never replaced
    assert _check_databases(settings) == []  # the throwaway database was dropped
