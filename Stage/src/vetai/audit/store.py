"""Postgres audit store, connected as vetai_app (insert and select only; triggers forbid changes).

Writes are serialised with a transaction-level advisory lock so concurrent queries still form one
unbroken chain. Any database error becomes AuditUnavailableError, so callers fail closed.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import psycopg

from vetai.audit.chain import GENESIS_HASH, AuditRecord, make_record
from vetai.audit.sink import AuditUnavailableError
from vetai.config import Database, DbRole, Settings
from vetai.db import connect

_CHAIN_LOCK = 7_420_001  # advisory lock key reserved for the audit chain

_COLUMNS = "trace_id, seq, stage, recorded_at, body, prev_hash, hash"


def _row(row: tuple[Any, ...]) -> AuditRecord:
    trace_id, seq, stage, recorded_at, body, prev_hash, hash_ = row
    return AuditRecord(trace_id, seq, stage, recorded_at, body, prev_hash, hash_)


class PostgresAuditSink:
    def __init__(
        self, settings: Settings, bundle: Mapping[str, str], dbname: str = Database.AUDIT.value
    ) -> None:
        self._settings = settings
        self._bundle = dict(bundle)
        self._dbname = dbname  # tests point this at a scratch database

    def _connect(self) -> psycopg.Connection:
        return connect(self._settings, self._dbname, DbRole.APP)

    def record(self, trace_id: UUID, stage: str, payload: Mapping[str, Any]) -> AuditRecord:
        try:
            with self._connect() as conn, conn.transaction():
                conn.execute("SELECT pg_advisory_xact_lock(%s)", (_CHAIN_LOCK,))
                last = conn.execute("SELECT hash FROM audit_event ORDER BY event_id DESC LIMIT 1").fetchone()
                # The database clock, read inside the lock, keeps recorded_at in write order (the insert
                # trigger refuses an event older than the last one).
                now_row = conn.execute("SELECT clock_timestamp()").fetchone()
                seq_row = conn.execute(
                    "SELECT COALESCE(MAX(seq) + 1, 0) FROM audit_event WHERE trace_id = %s", (trace_id,)
                ).fetchone()
                record = make_record(
                    trace_id=trace_id,
                    seq=int(seq_row[0]) if seq_row else 0,
                    stage=stage,
                    recorded_at=now_row[0] if now_row else datetime.now(UTC),
                    payload=payload,
                    bundle=self._bundle,
                    prev_hash=last[0] if last else GENESIS_HASH,
                )
                conn.execute(
                    f"INSERT INTO audit_event ({_COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s, %s)",  # noqa: S608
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
                return record
        except Exception as exc:
            # Deliberately broad: any failure to record (database, encoding, bug) must block the answer.
            raise AuditUnavailableError(f"audit write failed ({type(exc).__name__})") from exc

    def trace(self, trace_id: UUID) -> list[AuditRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT {_COLUMNS} FROM audit_event WHERE trace_id = %s ORDER BY seq",  # noqa: S608
                (trace_id,),
            ).fetchall()
        return [_row(r) for r in rows]

    def all_records(self) -> list[AuditRecord]:
        with self._connect() as conn:
            rows = conn.execute(f"SELECT {_COLUMNS} FROM audit_event ORDER BY event_id").fetchall()  # noqa: S608
        return [_row(r) for r in rows]


def read_all(conn: psycopg.Connection) -> list[AuditRecord]:
    """Every event in write order, over an existing connection (used after a restore)."""
    rows = conn.execute(f"SELECT {_COLUMNS} FROM audit_event ORDER BY event_id").fetchall()  # noqa: S608
    return [_row(r) for r in rows]
