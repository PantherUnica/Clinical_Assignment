"""Tests for the Phase 0 security and safety review fixes (items 1, 2, 3, 5, 7, 9)."""

from __future__ import annotations

import dataclasses
import io
import json
import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.types import Message

import check_repo
import make_env
from tests.unit.test_config import make
from vetai import logs
from vetai.api import create_app
from vetai.api.app import BodySizeLimit
from vetai.audit import MemoryAuditSink, verify_chain
from vetai.audit.chain import AuditRecord
from vetai.bundle import BUNDLE
from vetai.contracts import BlockedReason, QueryRequest
from vetai.pipeline import answer_query

pytestmark = pytest.mark.unit


# --- item 1: migrations are source code ---------------------------------------------------------


def test_migration_sql_is_allowed_but_other_sql_is_not(tmp_path: Path) -> None:
    migration = tmp_path / "migrations" / "vetai_audit" / "0001_audit_event.up.sql"
    dump = tmp_path / "backup.sql"
    for path in (migration, dump):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("CREATE TABLE t (id int);\n", encoding="utf-8")
    problems = check_repo.scan([migration, dump], tmp_path)
    assert [p.path for p in problems] == ["backup.sql"]


def test_migration_files_are_tracked_by_git() -> None:
    stage = Path(__file__).resolve().parents[2]
    files = {p.relative_to(stage).as_posix() for p in check_repo.candidate_files(stage)}
    assert "migrations/vetai_audit/0001_audit_event.up.sql" in files


def test_no_source_file_is_hidden_from_git() -> None:
    """A "models/" ignore rule once kept src/vetai/models out of the repository; CI found it."""
    stage = Path(__file__).resolve().parents[2]
    tracked = {p.relative_to(stage).as_posix() for p in check_repo.candidate_files(stage)}
    on_disk = {
        p.relative_to(stage).as_posix()
        for folder in ("src", "scripts", "tests", "migrations")
        for p in (stage / folder).rglob("*")
        if p.suffix in {".py", ".sql", ".md"} and "__pycache__" not in p.parts
    }
    assert sorted(on_disk - tracked) == []


# --- item 2: audit chain anchors and extra checks ------------------------------------------------


def _chain(n: int = 4) -> list[AuditRecord]:
    sink = MemoryAuditSink(BUNDLE)
    trace = uuid4()
    for i in range(n):
        sink.record(trace, "s", {"i": i})
    return sink.all_records()


@pytest.mark.safety
def test_cut_off_tail_is_detected_with_an_anchor() -> None:
    records = _chain()
    head = records[-1].hash
    assert verify_chain(records[:-1]) == []  # the chain alone cannot see a missing tail
    assert verify_chain(records[:-1], expected_head=head)  # an anchor can
    assert verify_chain(records, expected_head=head) == []


@pytest.mark.safety
def test_empty_chain_fails_against_an_anchor() -> None:
    assert verify_chain([], expected_head=_chain()[-1].hash)


def test_seq_gap_and_time_mismatch_are_detected() -> None:
    records = _chain()
    gap = [*records[:1], dataclasses.replace(records[1], seq=5)]
    assert any("not the next in its trace" in p.problem for p in verify_chain(gap))
    moved = records[1].recorded_at.replace(year=2001)
    shifted = [records[0], dataclasses.replace(records[1], recorded_at=moved)]
    assert any("recorded_at" in p.problem for p in verify_chain(shifted))


# --- item 3: body-size limit streams -------------------------------------------------------------


async def _run(
    middleware: BodySizeLimit, headers: list[tuple[bytes, bytes]], chunks: list[bytes]
) -> tuple[int, int, bool]:
    """Returns (status, number of receive() calls made, whether the inner app ran)."""
    calls = 0
    sent: list[Message] = []
    queue = [
        {"type": "http.request", "body": c, "more_body": i < len(chunks) - 1} for i, c in enumerate(chunks)
    ]

    async def receive() -> Message:
        nonlocal calls
        calls += 1
        return queue.pop(0) if queue else {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        sent.append(message)

    ran = False

    async def inner(scope: Any, rcv: Any, snd: Any) -> None:
        nonlocal ran
        ran = True
        await rcv()
        await snd({"type": "http.response.start", "status": 200, "headers": []})
        await snd({"type": "http.response.body", "body": b"ok"})

    middleware.app = inner
    scope = {"type": "http", "method": "POST", "path": "/", "headers": headers, "query_string": b""}
    await middleware(scope, receive, send)
    status = next(m["status"] for m in sent if m["type"] == "http.response.start")
    return status, calls, ran


@pytest.mark.anyio
async def test_chunked_body_over_limit_stops_reading_early() -> None:
    chunks = [b"x" * 600] * 20  # 12 000 bytes, no Content-Length
    status, calls, ran = await _run(BodySizeLimit(None, max_bytes=1_024), [], chunks)  # type: ignore[arg-type]
    assert status == 413 and not ran
    assert calls == 2  # stopped at the first chunk that crossed the limit


@pytest.mark.anyio
@pytest.mark.parametrize("declared", ["²", "-1", "1e3", "99999999"])
async def test_bad_or_large_content_length_is_413(declared: str) -> None:
    headers = [(b"content-length", declared.encode("utf-8"))]
    status, _, ran = await _run(BodySizeLimit(None, max_bytes=1_024), headers, [b"{}"])  # type: ignore[arg-type]
    assert status == 413 and not ran


@pytest.mark.anyio
async def test_small_chunked_body_reaches_the_app() -> None:
    status, _, ran = await _run(BodySizeLimit(None, max_bytes=1_024), [], [b"ab", b"cd"])  # type: ignore[arg-type]
    assert status == 200 and ran


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


# --- item 5: env file is created exclusively ------------------------------------------------------


def test_make_env_never_overwrites(tmp_path: Path) -> None:
    target = tmp_path / "vetai" / ".env"
    template = "VETAI_DB_APP_PASSWORD=CHANGE_ME\nVETAI_DB_PORT=55432\n"
    assert make_env.write_new(target, template) is True
    first = target.read_text(encoding="utf-8")
    assert "CHANGE_ME" not in first and "VETAI_DB_PORT=55432" in first
    assert make_env.write_new(target, template) is False
    assert target.read_text(encoding="utf-8") == first


# --- item 7: unexpected errors and bad text --------------------------------------------------------


class Explodes(MemoryAuditSink):
    def record(self, trace_id: UUID, stage: str, payload: Mapping[str, Any]) -> AuditRecord:
        raise RuntimeError("unexpected bug with question text inside")


@pytest.mark.safety
def test_unexpected_error_gives_blocked_not_500() -> None:
    response = answer_query(QueryRequest(question="Dose of meloxicam in cats?"), Explodes(BUNDLE))
    assert response.kind == "blocked"
    assert response.reason == BlockedReason.INTERNAL_ERROR  # type: ignore[union-attr]


@pytest.mark.parametrize("question", ["bad \ud800 text", "bell \x07 char"])
def test_invalid_text_is_rejected(question: str) -> None:
    with pytest.raises(ValidationError):
        QueryRequest(question=question)


def test_lone_surrogate_over_http_is_422_not_500() -> None:
    client = TestClient(create_app(make(), audit=MemoryAuditSink(BUNDLE), readiness=dict))
    body = '{"question": "bad \\ud800 text"}'
    result = client.post("/api/v1/clinical/query", content=body, headers={"content-type": "application/json"})
    assert result.status_code == 422


def test_validation_errors_do_not_echo_the_question() -> None:
    client = TestClient(create_app(make(), audit=MemoryAuditSink(BUNDLE), readiness=dict))
    secret_text = "Bella the cat, owner Mrs Smith"
    result = client.post("/api/v1/clinical/query", json={"question": secret_text, "species": "horse"})
    assert result.status_code == 422
    assert secret_text not in result.text and "horse" not in result.text


# --- item 9: log values, not just keys ---------------------------------------------------------------


def _log(**fields: Any) -> dict[str, Any]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logs.JsonFormatter())
    logger = logging.getLogger("vetai.test.review")
    logger.handlers[:] = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.info("evt", extra={"fields": fields})  # same path as log_event, any field names allowed
    line: dict[str, Any] = json.loads(stream.getvalue())
    return line


@pytest.mark.safety
def test_patient_text_under_an_allowed_key_is_redacted() -> None:
    line = _log(reason="Bella the cat has creatinine 310", stage="intake", flags=["ok", "free text here"])
    assert line["reason"] == logs.REDACTED
    assert line["stage"] == "intake"
    assert line["flags"] == ["ok", logs.REDACTED]


def test_envelope_keys_cannot_be_overwritten() -> None:
    line = _log(trace_id="forged", event="forged", level="forged")
    assert line["event"] == "evt" and line["level"] == "INFO" and line["trace_id"] != "forged"
