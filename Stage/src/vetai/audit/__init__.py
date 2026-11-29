"""Audit trail (FR-022, SAF-007, ADR-009): append-only, hash-chained, and required.

If an event cannot be written, AuditUnavailableError is raised and the caller must not answer.
"""

from vetai.audit.chain import GENESIS_HASH, AuditRecord, ChainProblem, make_record, verify_chain
from vetai.audit.sink import AuditSink, AuditUnavailableError, MemoryAuditSink
from vetai.audit.store import PostgresAuditSink

__all__ = [
    "GENESIS_HASH",
    "AuditRecord",
    "AuditSink",
    "AuditUnavailableError",
    "ChainProblem",
    "MemoryAuditSink",
    "PostgresAuditSink",
    "make_record",
    "verify_chain",
]
