"""Migrations round trip, audit store on real Postgres, backup and restore. Scratch databases only."""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import backup  # scripts/backup.py, on sys.path via tests/conftest.py
from vetai.api import create_app
from vetai.audit import AuditUnavailableError, PostgresAuditSink, verify_chain
from vetai.bundle import BUNDLE
from vetai.config import AdminSettings, Database, DbRole
from vetai.db import connect, migrations

pytestmark = pytest.mark.integration


def _tables(settings: AdminSettings, dbname: str) -> set[str]:
    with connect(settings, dbname, DbRole.SUPERUSER) as conn:
        return {r[0] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")}


EXPECTED = {
    Database.KNOWLEDGE: (
        [1, 2, 3, 4, 5, 6, 7, 8],
        {
            "knowledge_source",
            "passage",
            "passage_vector",
            "drug_dose",
            "drug_dose_review",
            "ontology_concept",
            "ontology_term",
            "ontology_is_a",
            "graph_mention",
        },
    ),
    Database.PATIENT: ([1], {"case_context"}),
    Database.AGENT_STATE: ([1], {"dat_run"}),
    Database.AUDIT: ([1, 2], {"audit_event"}),
}


@pytest.mark.parametrize("database", list(Database))
def test_migrations_up_down_up(
    settings: AdminSettings, scratch_db: Callable[[], str], database: Database
) -> None:
    versions, tables = EXPECTED[database]
    name = scratch_db()
    assert migrations.upgrade(settings, database, dbname=name) == versions
    assert migrations.upgrade(settings, database, dbname=name) == []  # idempotent
    assert _tables(settings, name) == tables | {"schema_migrations"}
    assert migrations.downgrade(settings, database, 0, dbname=name) == sorted(versions, reverse=True)
    assert _tables(settings, name) == {"schema_migrations"}
    assert migrations.upgrade(settings, database, dbname=name) == versions


def test_missing_migration_files_fail_loudly(settings: AdminSettings, tmp_path: Path) -> None:
    (tmp_path / Database.AUDIT.value).mkdir()
    with pytest.raises(migrations.MigrationError, match="no migrations found"):
        migrations.upgrade(settings, Database.AUDIT, tmp_path)


def test_downgrade_refused_in_production(settings: AdminSettings) -> None:
    prod = settings.model_copy(update={"environment": "production"})
    with pytest.raises(migrations.MigrationError, match="production"):
        migrations.downgrade(prod, Database.AUDIT, 0)


@pytest.fixture
def audit_db(settings: AdminSettings, scratch_db: Callable[[], str]) -> str:
    name = scratch_db()
    migrations.upgrade(settings, Database.AUDIT, dbname=name)
    return name


@pytest.mark.safety
def test_postgres_audit_chain_and_tamper_detection(settings: AdminSettings, audit_db: str) -> None:
    sink = PostgresAuditSink(settings, BUNDLE, dbname=audit_db)
    trace = uuid.uuid4()
    for stage in ("a", "b", "c"):
        sink.record(trace, stage, {"value": stage, "ratio": 0.1, "text": "café"})
    assert [r.seq for r in sink.trace(trace)] == [0, 1, 2]
    assert verify_chain(sink.all_records()) == []

    # A superuser bypasses the triggers and edits a row: the chain must expose it.
    with connect(settings, audit_db, DbRole.SUPERUSER) as conn:
        conn.execute("SET session_replication_role = replica")
        conn.execute('UPDATE audit_event SET body = replace(body, \'"value":"b"\', \'"value":"X"\')')
    problems = verify_chain(sink.all_records())
    assert any("content was changed" in p.problem for p in problems)


@pytest.mark.safety
def test_postgres_audit_concurrent_writers_keep_one_chain(settings: AdminSettings, audit_db: str) -> None:
    sink = PostgresAuditSink(settings, BUNDLE, dbname=audit_db)
    errors: list[BaseException] = []

    def write() -> None:
        try:
            trace = uuid.uuid4()
            for i in range(10):
                sink.record(trace, "s", {"i": i})
        except BaseException as exc:  # noqa: BLE001  collected and asserted below
            errors.append(exc)

    threads = [threading.Thread(target=write) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    records = sink.all_records()
    assert len(records) == 60
    assert verify_chain(records) == []


@pytest.mark.safety
def test_unreachable_audit_database_blocks_the_answer(settings: AdminSettings) -> None:
    sink = PostgresAuditSink(settings, BUNDLE, dbname="vetai_does_not_exist")
    with pytest.raises(AuditUnavailableError):
        sink.record(uuid.uuid4(), "s", {})
    client = TestClient(create_app(settings, audit=sink, readiness=lambda: {"x": True}))
    result = client.post("/api/v1/clinical/query", json={"question": "Dose of meloxicam in cats?"})
    assert result.status_code == 503 and result.json()["reason"] == "audit_unavailable"


def test_stub_query_end_to_end_on_real_audit(settings: AdminSettings, audit_db: str) -> None:
    sink = PostgresAuditSink(settings, BUNDLE, dbname=audit_db)
    client = TestClient(create_app(settings, audit=sink))
    assert client.get("/ready").json()["ready"] is True
    body = client.post("/api/v1/clinical/query", json={"question": "Causes of CKD in cats?"}).json()
    events = sink.trace(uuid.UUID(body["trace_id"]))
    assert [e.stage for e in events] == ["request_received", "knowledge_lookup", "response_sent"]
    assert events[-1].content()["payload"]["response"] == body
    assert verify_chain(sink.all_records()) == []


def test_backup_and_restore_round_trip(
    settings: AdminSettings, audit_db: str, scratch_db: Callable[[], str], tmp_path: Path
) -> None:
    sink = PostgresAuditSink(settings, BUNDLE, dbname=audit_db)
    for i in range(4):
        sink.record(uuid.uuid4(), "s", {"i": i})
    folder = backup.create(settings, root=tmp_path, databases=[audit_db])
    target = scratch_db()
    backup.restore(settings, folder, audit_db, into=target)
    restored = PostgresAuditSink(settings, BUNDLE, dbname=target).all_records()
    assert [r.hash for r in restored] == [r.hash for r in sink.all_records()]
    assert verify_chain(restored) == []
    with pytest.raises(backup.BackupError, match="already has tables"):
        backup.restore(settings, folder, audit_db, into=target)


def test_restore_refuses_a_corrupted_dump(settings: AdminSettings, audit_db: str, tmp_path: Path) -> None:
    folder = backup.create(settings, root=tmp_path, databases=[audit_db])
    dump_file = folder / f"{audit_db}.dump"
    dump_file.write_bytes(dump_file.read_bytes() + b"tampered")
    with pytest.raises(backup.BackupError, match="checksum"):
        backup.restore(settings, folder, audit_db, into="vetai_restore_unused", force=True)
