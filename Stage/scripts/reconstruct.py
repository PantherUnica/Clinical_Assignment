"""Reconstruct one query from the audit store alone, and verify the whole audit chain (FR-022).

Usage:  python scripts/reconstruct.py <trace_id>
        python scripts/reconstruct.py --verify-chain [--expect-head HASH]

Always prints the number of events and the head hash (the hash of the newest event). Record that head
hash somewhere safe: passing it later as --expect-head detects events cut off the end of the chain,
which the chain alone cannot notice (ADR-009).

Exit codes: 0 intact, 1 trace not found, 2 chain broken or head differs.
"""

from __future__ import annotations

import argparse
import json
import sys
from uuid import UUID

from vetai.audit import GENESIS_HASH, PostgresAuditSink, verify_chain
from vetai.audit.chain import AuditRecord
from vetai.bundle import BUNDLE
from vetai.config import get_settings


def describe(records: list[AuditRecord]) -> str:
    lines = []
    for record in records:
        content = record.content()
        lines.append(f"[{record.seq}] {record.recorded_at.isoformat()}  {record.stage}")
        lines.append("    payload: " + json.dumps(content["payload"], ensure_ascii=False, sort_keys=True))
        lines.append("    bundle:  " + json.dumps(content["bundle"], sort_keys=True))
        lines.append(f"    hash:    {record.hash}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reconstruct a query from the audit trail")
    parser.add_argument("trace_id", nargs="?", type=UUID)
    parser.add_argument("--verify-chain", action="store_true")
    parser.add_argument("--expect-head", help="head hash recorded earlier; detects a cut-off chain")
    args = parser.parse_args(argv)
    sink = PostgresAuditSink(get_settings(), BUNDLE)

    records = sink.all_records()
    problems = verify_chain(records, expected_head=args.expect_head)
    if args.trace_id:
        trace = sink.trace(args.trace_id)
        if not trace:
            print(f"No audit events for trace {args.trace_id}")
            return 1
        print(describe(trace))
    head = records[-1].hash if records else GENESIS_HASH
    print(f"Audit events: {len(records)}   head hash: {head}")
    if not records:
        print("WARNING: the audit table is empty. If queries were answered before, events are missing.")
    if problems:
        print(f"AUDIT CHAIN BROKEN: {len(problems)} problem(s)")
        print("\n".join(f"  - {p}" for p in problems))
        return 2
    print(
        "Audit chain intact." + ("" if args.expect_head else " (Pass --expect-head to also check the end.)")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
