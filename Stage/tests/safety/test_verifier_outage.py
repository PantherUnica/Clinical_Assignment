"""Fail closed on the verifier: if it errors, hangs or returns something malformed, no answer is given
(S-6, SAF-009, ADR-009; P1-T07). Never skipped."""

from __future__ import annotations

import threading
import time
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

import pytest

from vetai.audit import AuditRecord, AuditUnavailableError, MemoryAuditSink, verify_chain
from vetai.bundle import BUNDLE
from vetai.contracts import BlockedReason, Claim, DoseStatement, QueryRequest, Species
from vetai.contracts.evidence import Citation, LicenceStatus
from vetai.contracts.verification import ClaimVerdict, Passage, RejectReason, VerificationResult
from vetai.entailment import EntailmentVerifier
from vetai.models.gateway import EntailmentResult
from vetai.models.providers import FakeProvider
from vetai.pipeline import Draft, answer_query
from vetai.verify import DeterministicVerifier

pytestmark = pytest.mark.safety

PASSAGE = Passage(
    source_id="syn-outage",
    section="Fictozolam",
    text="SYNTHETIC TEST PASSAGE (invented drug, not clinical guidance). Fictozolam is given to dogs "
    "at 2 mg/kg PO every 12 hours. Fictozolam belongs to the imaginary sedative class.",
)
GOOD = Claim(
    claim_id="c1",
    species=Species.DOG,
    dose=DoseStatement.model_validate(
        {"drug": "fictozolam", "species": "dog", "amount_min": 2, "unit": "mg/kg", "route": "PO"}
    ),
    text="Fictozolam is given to dogs at 2 mg/kg PO every 12 hours.",
    quote="Fictozolam is given to dogs at 2 mg/kg PO every 12 hours.",
    source_ids=["syn-outage"],
)
# Nothing in it must be quoted, so a writer's own sentence about it is checked again.
PLAIN_TEXT = "Fictozolam belongs to the imaginary sedative class."
PLAIN = Claim(claim_id="c3", text=PLAIN_TEXT, quote=PLAIN_TEXT, source_ids=["syn-outage"])
INVENTED = Claim(
    claim_id="c2",
    text="Fictozolam is given to dogs at 20 mg/kg PO every 12 hours.",
    quote="Fictozolam is given to dogs at 20 mg/kg PO every 12 hours.",
    source_ids=["syn-outage"],
)
REQUEST = QueryRequest(question="Fictozolam dose in dogs?", species="dog")


def draft_of(*claims: Claim) -> Draft:
    citation = Citation(
        source_id="syn-outage",
        title="Synthetic formulary",
        pdf_page_start=1,
        pdf_page_end=1,
        quote="placeholder",
        licence=LicenceStatus.CLEARED,
    )
    return Draft(claims=list(claims), passages=[PASSAGE], citations={"syn-outage": citation})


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


class WorksOnce:
    """Verifies the claims, then fails when the written sentences are re-checked."""

    def __init__(self) -> None:
        self.calls = 0

    def verify(self, claims: Sequence[Claim], passages: Sequence[Passage]) -> VerificationResult:
        self.calls += 1
        if self.calls > 1:
            raise RuntimeError("re-check down")
        return DeterministicVerifier().verify(claims, passages)


def test_recheck_error_blocks_the_answer() -> None:
    sink = MemoryAuditSink(BUNDLE)
    verifier = WorksOnce()
    response = answer_query(
        REQUEST,
        sink,
        draft_source=lambda _: replace(
            draft_of(PLAIN),
            passages=[Passage(source_id="syn-outage", text=PLAIN_TEXT, section="Fictozolam in dogs")],
        ),
        writer=lambda *_: f"{PLAIN.text} [1]",
        verifier=verifier,
    )
    assert verifier.calls == 2
    assert_blocked(response)
    assert "verifier_unavailable" in [r.stage for r in sink.all_records()]


def test_writer_error_blocks_the_answer() -> None:
    def writer(*_: Any) -> str:
        raise RuntimeError("model down")

    sink = MemoryAuditSink(BUNDLE)
    response = answer_query(REQUEST, sink, draft_source=lambda _: draft_of(GOOD), writer=writer)
    assert response.kind == "blocked" and response.reason == BlockedReason.MODEL_UNAVAILABLE
    assert "writer_unavailable" in [r.stage for r in sink.all_records()]


def test_accepted_verdict_without_a_quote_position_blocks_the_answer() -> None:
    result = real([GOOD]).model_copy(update={"verdicts": [accepted_verdict("c1")]})
    assert_blocked(
        answer_query(
            REQUEST, MemoryAuditSink(BUNDLE), draft_source=lambda _: draft_of(GOOD), verifier=Returns(result)
        )
    )


class FailsAtStage(MemoryAuditSink):
    def __init__(self, stage: str) -> None:
        super().__init__(BUNDLE)
        self.stage = stage

    def record(self, trace_id: Any, stage: str, payload: Any) -> AuditRecord:
        if stage == self.stage:
            raise AuditUnavailableError("simulated outage")
        return super().record(trace_id, stage, payload)


@pytest.mark.parametrize("stage", ["verification", "output_recheck", "response_sent"])
def test_audit_down_after_verification_blocks_the_answer(stage: str) -> None:
    response = answer_query(REQUEST, FailsAtStage(stage), draft_source=lambda _: draft_of(GOOD))
    assert response.kind == "blocked" and response.reason == BlockedReason.AUDIT_UNAVAILABLE


# ---------------------------------------------------------------- the entailment layer, with a fake model


class DeadModel(FakeProvider):
    def entailment(self, premise: str, hypothesis: str) -> EntailmentResult:
        raise ConnectionError("model down")


def with_entailment(provider: FakeProvider) -> EntailmentVerifier:
    return EntailmentVerifier(DeterministicVerifier(), provider)


def test_entailment_model_configured_but_down_blocks_the_answer() -> None:
    response = answer_query(
        REQUEST,
        MemoryAuditSink(BUNDLE),
        draft_source=lambda _: draft_of(GOOD),
        verifier=with_entailment(DeadModel()),
    )
    assert_blocked(response)


def test_entailment_can_only_turn_an_accept_into_a_reject() -> None:
    # The fake model entails only text found in the quote, so this true re-wording is not entailed.
    reworded = GOOD.model_copy(update={"text": "Dogs are given fictozolam at 2 mg/kg PO every 12 hours."})
    assert real([reworded]).verdicts[0].verified
    result = with_entailment(FakeProvider()).verify([reworded, INVENTED], [PASSAGE])
    assert [v.verified for v in result.verdicts] == [False, False]
    assert result.verdicts[0].reasons == [RejectReason.NOT_ENTAILED]
    assert result.verdicts[1] == real([INVENTED]).verdicts[0]


def test_entailment_leaves_a_supported_claim_accepted_and_is_repeatable() -> None:
    plain = GOOD.model_copy(update={"text": "Fictozolam is given to dogs at 2 mg/kg PO every 12 hours"})
    first, again = (with_entailment(FakeProvider()).verify([plain], [PASSAGE]) for _ in range(2))
    assert first == again and first.verdicts[0].verified
    assert first.verifier_version.endswith("+entailment")
    assert first.config_hash != real([plain]).config_hash


def test_without_a_draft_source_the_verifier_is_never_called() -> None:
    response = answer_query(REQUEST, MemoryAuditSink(BUNDLE), verifier=Raises())
    assert response.kind == "no_evidence"
