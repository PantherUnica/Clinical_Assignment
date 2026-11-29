"""API service with an in-memory audit: health, readiness, limits, and a reconstructable stub query."""

from __future__ import annotations

from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from tests.unit.test_config import make
from vetai.api import create_app
from vetai.audit import MemoryAuditSink, verify_chain
from vetai.bundle import BUNDLE

pytestmark = pytest.mark.unit


def client(sink: MemoryAuditSink | None = None, ready: bool = True, **settings: object) -> TestClient:
    app = create_app(
        make(**settings),
        audit=sink or MemoryAuditSink(BUNDLE),
        readiness=lambda: {"vetai_audit": ready, "vetai_knowledge": True},
    )
    return TestClient(app)


def test_health() -> None:
    assert client().get("/health").json()["status"] == "ok"


@pytest.mark.parametrize(("ready", "status"), [(True, 200), (False, 503)])
def test_readiness_reflects_databases(ready: bool, status: int) -> None:
    result = client(ready=ready).get("/ready")
    assert result.status_code == status
    assert result.json()["ready"] is ready


def test_stub_query_is_contract_valid_and_reconstructable() -> None:
    sink = MemoryAuditSink(BUNDLE)
    result = client(sink).post(
        "/api/v1/clinical/query", json={"question": "Causes of CKD in cats?", "species": "cat"}
    )
    assert result.status_code == 200
    body = result.json()
    assert body["kind"] == "no_evidence"
    events = sink.trace(UUID(body["trace_id"]))
    assert [e.stage for e in events] == ["request_received", "knowledge_lookup", "response_sent"]
    assert events[0].content()["payload"]["question"] == "Causes of CKD in cats?"
    assert events[-1].content()["payload"]["response"] == body
    assert all(e.content()["bundle"] == BUNDLE for e in events)
    assert verify_chain(sink.all_records()) == []


def test_oversized_body_is_rejected() -> None:
    result = client(max_request_bytes=1_024).post("/api/v1/clinical/query", json={"question": "x" * 2_000})
    assert result.status_code == 413


def test_too_long_question_is_rejected() -> None:
    result = client(max_question_chars=100).post("/api/v1/clinical/query", json={"question": "y" * 200})
    assert result.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [{}, {"question": ""}, {"question": "ok question", "species": "horse"}, {"question": "ok", "extra": 1}],
)
def test_invalid_requests_are_rejected(payload: dict[str, object]) -> None:
    assert client().post("/api/v1/clinical/query", json=payload).status_code == 422
