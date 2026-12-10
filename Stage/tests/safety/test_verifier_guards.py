"""Guards that could be deleted without any other test noticing (independent review of 2026-12-10, M4)."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from vetai.audit import MemoryAuditSink
from vetai.bundle import BUNDLE
from vetai.contracts import Claim, DoseStatement, QueryRequest, Species
from vetai.contracts.verification import Passage, RejectReason, VerificationResult
from vetai.pipeline import Draft, answer_query
from vetai.verify import verify_claims

pytestmark = pytest.mark.safety

TEXT = "Fictozolam is well tolerated in healthy dogs after 3 visits."
DOSE_TEXT = "Dogs: fictozolam 2 mg/kg PO every 12 hours for 15 days."
PASSAGE = Passage(source_id="syn", text=f"{TEXT}\n{DOSE_TEXT}")


def reasons(claim: Claim) -> list[RejectReason]:
    return verify_claims([claim], [PASSAGE]).verdicts[0].reasons


def claim(text: str, quote: str = TEXT, **fields: object) -> Claim:
    return Claim.model_validate(
        {"claim_id": "c", "text": text, "quote": quote, "source_ids": ["syn"], **fields}
    )


def test_the_true_claims_pass() -> None:
    assert reasons(claim(TEXT)) == [] and reasons(claim(DOSE_TEXT, DOSE_TEXT)) == []


def test_one_unknown_citation_of_two_is_enough_to_refuse() -> None:
    assert RejectReason.UNKNOWN_CITATION in reasons(claim(TEXT, source_ids=["syn", "made-up"]))


def test_one_added_word_is_enough_to_refuse() -> None:
    assert RejectReason.ADDED_CONTENT in reasons(
        claim("Fictozolam is well tolerated in healthy dogs after 3 sedated visits.")
    )


def test_a_species_only_in_the_claims_field_is_checked() -> None:
    plain = "Fictozolam is well tolerated after 3 visits."
    assert reasons(claim(plain, species=Species.DOG)) == []
    assert RejectReason.SPECIES_NOT_IN_SOURCE in reasons(claim(plain, species=Species.CAT))


def test_a_number_without_a_unit_is_checked() -> None:
    assert RejectReason.QUANTITY_NOT_IN_QUOTE in reasons(claim(TEXT.replace("3", "4")))


def dose(**fields: object) -> dict[str, object]:
    return DoseStatement.model_validate(
        {"drug": "fictozolam", "species": "dog", "amount_min": 2, "unit": "mg/kg", "route": "PO", **fields}
    ).model_dump()


def test_the_structured_dose_must_be_the_one_in_the_text() -> None:
    assert reasons(claim(DOSE_TEXT, DOSE_TEXT, species=Species.DOG, dose=dose(duration="15 days"))) == []
    assert reasons(claim(DOSE_TEXT, DOSE_TEXT, species=Species.DOG, dose=dose(amount_min=3)))


def test_a_second_dose_in_the_text_disagrees_with_the_structured_one() -> None:
    text = "Dogs: fictozolam 2 mg/kg PO or 9 mg/kg PO."
    passage = Passage(source_id="syn", text=text)
    two = claim(text, text, species=Species.DOG, dose=dose())
    assert RejectReason.DOSE_NOT_BOUND in verify_claims([two], [passage]).verdicts[0].reasons


@pytest.mark.parametrize("duration", ["5 days", "15 weeks", "for life"])
def test_a_duration_the_quote_does_not_give_is_refused(duration: str) -> None:
    assert RejectReason.QUANTITY_NOT_IN_QUOTE in reasons(
        claim(DOSE_TEXT, DOSE_TEXT, species=Species.DOG, dose=dose(duration=duration))
    )


class Renames:
    """A verifier that accepts a claim on the strength of another source."""

    def __init__(self, source_id: str) -> None:
        self.source_id = source_id

    def verify(self, claims: Sequence[Claim], passages: Sequence[Passage]) -> VerificationResult:
        result = verify_claims(claims, passages)
        verdicts = [v.model_copy(update={"source_id": self.source_id}) for v in result.verdicts]
        return result.model_copy(update={"verdicts": verdicts})


@pytest.mark.parametrize("source_id", ["made-up", "other"])
def test_an_accept_naming_a_source_the_claim_does_not_cite_blocks_the_answer(source_id: str) -> None:
    draft = Draft([claim(TEXT)], [PASSAGE, Passage(source_id="other", text=TEXT)])
    response = answer_query(
        QueryRequest(question="Is it tolerated?"),
        MemoryAuditSink(BUNDLE),
        draft_source=lambda _: draft,
        verifier=Renames(source_id),
    )
    assert response.kind == "blocked" and response.reason == "verifier_unavailable"
