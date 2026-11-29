"""The audit interface every pipeline stage writes to, plus an in-memory version for tests."""

from __future__ import annotations

import threading
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID

from vetai.audit.chain import GENESIS_HASH, AuditRecord, make_record


class AuditUnavailableError(RuntimeError):
    """The audit event could not be written. The caller must block the answer (fail closed)."""


class AuditSink(Protocol):
    def record(self, trace_id: UUID, stage: str, payload: Mapping[str, Any]) -> AuditRecord:
        """Append one event. Raises AuditUnavailableError on any failure."""
        ...

    def trace(self, trace_id: UUID) -> list[AuditRecord]:
        """Every event of one query, in order."""
        ...

    def all_records(self) -> list[AuditRecord]:
        """Every event, in write order, for chain verification."""
        ...


class MemoryAuditSink:
    """In-memory audit for unit tests. Set `fail = True` to simulate an outage."""

    def __init__(self, bundle: Mapping[str, str]) -> None:
        self._bundle = dict(bundle)
        self._records: list[AuditRecord] = []
        self._lock = threading.Lock()
        self.fail = False

    def record(self, trace_id: UUID, stage: str, payload: Mapping[str, Any]) -> AuditRecord:
        if self.fail:
            raise AuditUnavailableError("audit store unavailable (simulated)")
        with self._lock:
            prev = self._records[-1].hash if self._records else GENESIS_HASH
            seq = sum(r.trace_id == trace_id for r in self._records)
            record = make_record(
                trace_id=trace_id,
                seq=seq,
                stage=stage,
                recorded_at=datetime.now(UTC),
                payload=payload,
                bundle=self._bundle,
                prev_hash=prev,
            )
            self._records.append(record)
            return record

    def trace(self, trace_id: UUID) -> list[AuditRecord]:
        return [r for r in self._records if r.trace_id == trace_id]

    def all_records(self) -> list[AuditRecord]:
        return list(self._records)
