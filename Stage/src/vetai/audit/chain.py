"""Pure hashing logic for the audit chain. No database here, so it is easy to test exhaustively.

Each event's `body` is canonical JSON (sorted keys, no spaces) that includes the previous event's hash.
hash = sha256(body). Changing, inserting or removing any event in the middle breaks the chain.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

GENESIS_HASH = "0" * 64


def canonical_json(value: Mapping[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class AuditRecord:
    trace_id: UUID
    seq: int
    stage: str
    recorded_at: datetime
    body: str
    prev_hash: str
    hash: str

    def content(self) -> dict[str, Any]:
        parsed: dict[str, Any] = json.loads(self.body)
        return parsed


def make_record(
    *,
    trace_id: UUID,
    seq: int,
    stage: str,
    recorded_at: datetime,
    payload: Mapping[str, Any],
    bundle: Mapping[str, str],
    prev_hash: str,
) -> AuditRecord:
    if recorded_at.tzinfo is None:
        raise ValueError("recorded_at must be timezone-aware")
    body = canonical_json(
        {
            "trace_id": str(trace_id),
            "seq": seq,
            "stage": stage,
            "recorded_at": recorded_at.isoformat(),
            "payload": dict(payload),
            "bundle": dict(bundle),
            "prev_hash": prev_hash,
        }
    )
    return AuditRecord(trace_id, seq, stage, recorded_at, body, prev_hash, sha256(body))


@dataclass(frozen=True)
class ChainProblem:
    position: int
    trace_id: UUID
    seq: int
    problem: str

    def __str__(self) -> str:
        return f"event #{self.position} (trace {self.trace_id}, seq {self.seq}): {self.problem}"


def _same_instant(text: object, moment: datetime) -> bool:
    """Compare as instants, not strings: the database may hand back another time-zone offset."""
    if not isinstance(text, str):
        return False
    try:
        return datetime.fromisoformat(text) == moment
    except ValueError:
        return False


def verify_chain(
    records: Iterable[AuditRecord],
    start_hash: str = GENESIS_HASH,
    *,
    expected_head: str | None = None,
) -> list[ChainProblem]:
    """Check every record in write order. Returns every problem found (empty list = intact).

    The chain alone cannot notice events cut off the END (there is nothing after them to break).
    Pass `expected_head`, a head hash recorded earlier somewhere safe, to detect that too.
    """
    problems: list[ChainProblem] = []
    expected_prev = start_hash
    next_seq: dict[UUID, int] = {}
    last: AuditRecord | None = None
    for position, record in enumerate(records):

        def note(text: str, record: AuditRecord = record, position: int = position) -> None:
            problems.append(ChainProblem(position, record.trace_id, record.seq, text))

        if sha256(record.body) != record.hash:
            note("body does not match its hash (content was changed)")
        if record.prev_hash != expected_prev:
            note("does not link to the previous event (an event was removed, inserted or reordered)")
        expected_seq = next_seq.get(record.trace_id, 0)
        if record.seq != expected_seq:
            note(f"seq {record.seq} is not the next in its trace (expected {expected_seq})")
        next_seq[record.trace_id] = record.seq + 1
        if last is not None and record.recorded_at < last.recorded_at:
            note("recorded_at is earlier than the previous event")
        try:
            content = record.content()
        except json.JSONDecodeError:
            note("body is not valid JSON")
        else:
            if content.get("prev_hash") != record.prev_hash:
                note("prev_hash column differs from the hashed body")
            if (
                content.get("trace_id") != str(record.trace_id)
                or content.get("seq") != record.seq
                or content.get("stage") != record.stage
            ):
                note("trace_id, seq or stage column differs from the hashed body")
            if not _same_instant(content.get("recorded_at"), record.recorded_at):
                note("recorded_at column differs from the hashed body")
        expected_prev = record.hash
        last = record
    if expected_head is not None:
        head = last.hash if last is not None else start_hash
        if head != expected_head:
            problems.append(
                ChainProblem(
                    -1,
                    last.trace_id if last else UUID(int=0),
                    last.seq if last else -1,
                    "head hash differs from the expected anchor (events cut off or replaced)",
                )
            )
    return problems
