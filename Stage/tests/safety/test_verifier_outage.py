"""Fail closed on the verifier: if it errors, hangs or returns something malformed, no answer is given
(S-6, SAF-009, ADR-009; P1-T07). Never skipped."""

from __future__ import annotations

import threading
import time
from collections.abc import Sequence
from typing import Any

import pytest

from vetai.audit import MemoryAuditSink, verify_chain
from vetai.bundle import BUNDLE
from vetai.contracts import BlockedReason, Claim, QueryRequest
from vetai.contracts.verification import ClaimVerdict, Passage, VerificationResult
from vetai.pipeline import Draft, answer_query
from vetai.verify import DeterministicVerifier

pytestmark = pytest.mark.safety

PASSAGE = Passage(
    source_id="syn-outage",
    text="SYNTHETIC TEST PASSAGE: invented drug, not clinical guidance. Fictozolam is given to dogs "
    "at 2 mg/kg PO every 12 hours.",
)
GOOD = Claim(
    claim_id="c1",
    text="Fictozolam is given to dogs at 2 mg/kg PO every 12 hours.",
    quote="Fictozolam is given to dogs at 2 mg/kg PO every 12 hours.",
    source_ids=["syn-outage"],
)
INVENTED = Claim(
    claim_id="c2",
    text="Fictozolam is given to dogs at 20 mg/kg PO every 12 hours.",
    quote="Fictozolam is given to dogs at 20 mg/kg PO every 12 hours.",
    source_ids=["syn-outage"],
)
REQUEST = QueryRequest(question="Fictozolam dose in dogs?", species="dog")


def draft_of(*claims: Claim) -> Draft:
    return Draft(claims=list(claims), passages=[PASSAGE])


class Raises:
    def verify(self, claims: Sequence[Claim], passages: Sequence[Passage]) -> VerificationResult:
        raise RuntimeError("verifier down")


class Returns:
    def __init__(self, value: Any) -> None:
        self.value = value

    def verify(self, claims: Sequence[Claim], passages: Sequence[Passage]) -> VerificationResult:
        return self.value  # type: ignore[no-any-return]


class Hangs:
    def __init__(self) -> None:
        self.release = threading.Event()

    def verify(self, claims: Sequence[Claim], passages: Sequence[Passage]) -> VerificationResult:
        self.release.wait(10)
        return DeterministicVerifier().verify(claims, passages)


def real(claims: Sequence[Claim]) -> VerificationResult:
    return DeterministicVerifier().verify(claims, [PASSAGE])


def accepted_verdict(claim_id: str) -> ClaimVerdict:
    return ClaimVerdict(claim_id=claim_id, verified=True, reasons=[], source_id="syn-outage")


MALFORMED = {
    "not a result": {"verdicts": []},
    "none": None,
    "too few verdicts": real([GOOD]).model_copy(update={"verdicts": []}),
    "too many verdicts": real([GOOD]).model_copy(
        update={"verdicts": [accepted_verdict("c1"), accepted_verdict("c1")]}
    ),
    "wrong claim id": real([GOOD]).model_copy(update={"verdicts": [accepted_verdict("other")]}),
    "accepted with a reason, built unchecked": VerificationResult.model_construct(
        verdicts=[ClaimVerdict.model_construct(claim_id="c1", verified=True, reasons=["added_content"])],
        verifier_version="2.0.0",
        config_hash="0" * 64,
    ),
}


def assert_blocked(response: Any) -> None:
    assert response.kind == "blocked"
    assert response.reason == BlockedReason.VERIFIER_UNAVAILABLE
    dumped = response.model_dump(mode="json")
    assert "answer" not in dumped and "citations" not in dumped


def test_verifier_error_blocks_the_answer() -> None:
    sink = MemoryAuditSink(BUNDLE)
    assert_blocked(answer_query(REQUEST, sink, draft_source=lambda _: draft_of(GOOD), verifier=Raises()))
    stages = [r.stage for r in sink.all_records()]
    assert "verifier_unavailable" in stages and "response_sent" in stages
    assert verify_chain(sink.all_records()) == []


@pytest.mark.parametrize("name", sorted(MALFORMED))
def test_malformed_verifier_output_blocks_the_answer(name: str) -> None:
    response = answer_query(
        REQUEST,
        MemoryAuditSink(BUNDLE),
        draft_source=lambda _: draft_of(GOOD),
        verifier=Returns(MALFORMED[name]),
    )
    assert_blocked(response)


def test_verifier_timeout_blocks_the_answer() -> None:
    hangs = Hangs()
    started = time.perf_counter()
    try:
        response = answer_query(
            REQUEST,
            MemoryAuditSink(BUNDLE),
            draft_source=lambda _: draft_of(GOOD),
            verifier=hangs,
            verifier_timeout_s=0.1,
        )
    finally:
        hangs.release.set()
    assert time.perf_counter() - started < 5
    assert_blocked(response)


def test_all_claims_rejected_gives_no_evidence_and_audits_the_verdicts() -> None:
    sink = MemoryAuditSink(BUNDLE)
    response = answer_query(REQUEST, sink, draft_source=lambda _: draft_of(INVENTED))
    assert response.kind == "no_evidence"
    [verification] = [r for r in sink.all_records() if r.stage == "verification"]
    payload = verification.content()["payload"]
    [verdict] = payload["verdicts"]
    assert verdict["claim_id"] == "c2" and verdict["verified"] is False and verdict["reasons"]
    assert "Fictozolam" not in verification.body
    assert verify_chain(sink.all_records()) == []


def test_verified_claims_are_not_an_answer_until_composition_exists() -> None:
    """Writing the answer from verified claims is P1-T06; until then the path must not answer."""
    response = answer_query(REQUEST, MemoryAuditSink(BUNDLE), draft_source=lambda _: draft_of(GOOD))
    assert response.kind == "blocked"


def test_without_a_draft_source_the_verifier_is_never_called() -> None:
    response = answer_query(REQUEST, MemoryAuditSink(BUNDLE), verifier=Raises())
    assert response.kind == "no_evidence"
