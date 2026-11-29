"""Audit hash chain: intact chains verify; any edit, removal, insertion or reorder is detected."""

from __future__ import annotations

import dataclasses
import threading
from uuid import uuid4

import pytest

from vetai.audit import MemoryAuditSink, verify_chain
from vetai.audit.chain import AuditRecord, sha256
from vetai.bundle import BUNDLE

pytestmark = [pytest.mark.unit, pytest.mark.safety]


def chain(n: int = 5) -> list[AuditRecord]:
    sink = MemoryAuditSink(BUNDLE)
    trace = uuid4()
    for i in range(n):
        sink.record(trace, f"stage_{i}", {"i": i, "text": "café ✓"})
    return sink.all_records()


def test_intact_chain_verifies() -> None:
    assert verify_chain(chain()) == []


def test_sequence_numbers_are_per_trace() -> None:
    sink = MemoryAuditSink(BUNDLE)
    a, b = uuid4(), uuid4()
    for trace in (a, b, a, b, a):
        sink.record(trace, "s", {})
    assert [r.seq for r in sink.trace(a)] == [0, 1, 2]
    assert [r.seq for r in sink.trace(b)] == [0, 1]


def test_changed_body_is_detected() -> None:
    records = chain()
    forged = records[2].body.replace('"i":2', '"i":99')
    records[2] = dataclasses.replace(records[2], body=forged)
    problems = verify_chain(records)
    assert any(p.position == 2 and "content was changed" in p.problem for p in problems)


def test_changed_body_with_recomputed_hash_breaks_the_next_link() -> None:
    records = chain()
    forged = records[2].body.replace('"i":2', '"i":99')
    records[2] = dataclasses.replace(records[2], body=forged, hash=sha256(forged))
    problems = verify_chain(records)
    assert any(p.position == 3 and "does not link" in p.problem for p in problems)


def test_removed_event_is_detected() -> None:
    records = chain()
    del records[1]
    assert any("does not link" in p.problem for p in verify_chain(records))


def test_reordered_events_are_detected() -> None:
    records = chain()
    records[1], records[2] = records[2], records[1]
    assert verify_chain(records)


def test_column_differing_from_body_is_detected() -> None:
    records = chain()
    records[0] = dataclasses.replace(records[0], stage="something_else")
    assert any("differs from the hashed body" in p.problem for p in verify_chain(records))


def test_concurrent_writes_keep_one_valid_chain() -> None:
    sink = MemoryAuditSink(BUNDLE)

    def write() -> None:
        trace = uuid4()
        for i in range(20):
            sink.record(trace, "s", {"i": i})

    threads = [threading.Thread(target=write) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(sink.all_records()) == 160
    assert verify_chain(sink.all_records()) == []


def test_naive_timestamp_is_refused() -> None:
    from datetime import datetime

    from vetai.audit import GENESIS_HASH, make_record

    with pytest.raises(ValueError, match="timezone"):
        make_record(
            trace_id=uuid4(),
            seq=0,
            stage="s",
            recorded_at=datetime(2026, 1, 1),
            payload={},
            bundle={},
            prev_hash=GENESIS_HASH,
        )
