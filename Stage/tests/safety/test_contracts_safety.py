"""Safety properties enforced by the contracts (SAF-002, FR-010, FR-015, AI-002). Never skipped."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from pydantic import TypeAdapter, ValidationError

from vetai.contracts import (
    AnswerResponse,
    BlockedReason,
    BlockedResponse,
    ChildName,
    ChildResult,
    Citation,
    Claim,
    DoseFound,
    DoseStatement,
    DoseUnit,
    Evidence,
    LicenceStatus,
    NoData,
    NoEvidenceResponse,
    PharmacologyResult,
    QueryResponse,
    Route,
    Species,
)

pytestmark = pytest.mark.safety


def citation(**overrides: Any) -> Citation:
    base: dict[str, Any] = {
        "source_id": "plumbs:p2262",
        "title": "Plumb's Veterinary Drug Handbook",
        "pdf_page_start": 2262,
        "pdf_page_end": 2263,
        "printed_page": "2262",
        "quote": "Cats: 0.1 mg/kg PO once on day 1.",
        "licence": LicenceStatus.NOT_CLEARED,
    }
    return Citation(**{**base, **overrides})


def dose(**overrides: Any) -> DoseStatement:
    base: dict[str, Any] = {
        "drug": "meloxicam",
        "species": Species.CAT,
        "amount_min": Decimal("0.1"),
        "unit": DoseUnit.MG_PER_KG,
        "route": Route.PO,
    }
    return DoseStatement(**{**base, **overrides})


# --- doses and species -----------------------------------------------------------------------


def test_dose_without_species_is_rejected() -> None:
    with pytest.raises(ValidationError):
        DoseStatement(drug="meloxicam", amount_min=Decimal("0.1"), unit=DoseUnit.MG_PER_KG, route=Route.PO)  # type: ignore[call-arg]


def test_unknown_species_is_rejected() -> None:
    with pytest.raises(ValidationError):
        dose(species="horse")


def test_inverted_dose_range_is_rejected() -> None:
    with pytest.raises(ValidationError):
        dose(amount_min=Decimal("2"), amount_max=Decimal("1"))


@pytest.mark.parametrize("amount", [Decimal("0"), Decimal("-1")])
def test_zero_or_negative_dose_is_rejected(amount: Decimal) -> None:
    with pytest.raises(ValidationError):
        dose(amount_min=amount)


def test_claim_with_dose_but_no_species_is_rejected() -> None:
    with pytest.raises(ValidationError, match="must state its species"):
        Claim(claim_id="c1", text="Give 0.1 mg/kg.", quote="0.1 mg/kg", source_ids=["s1"], dose=dose())


def test_claim_dose_for_other_species_is_rejected() -> None:
    """The PoC verifier accepted a cat being given the dog dose (finding F1). The contract refuses it."""
    with pytest.raises(ValidationError, match="does not match"):
        Claim(
            claim_id="c1",
            text="Cats: 0.2 mg/kg.",
            quote="Dogs: 0.2 mg/kg",
            source_ids=["s1"],
            species=Species.CAT,
            dose=dose(species=Species.DOG),
        )


def test_claim_without_source_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Claim(claim_id="c1", text="x", quote="x", source_ids=[])


# --- pharmacology: a dose for the confirmed species, or explicit no_data, never both -------------


def test_dose_found_for_other_species_is_rejected() -> None:
    with pytest.raises(ValidationError, match="another species"):
        DoseFound(drug="meloxicam", species=Species.CAT, doses=[dose(species=Species.DOG)], source_ids=["s"])


def test_dose_found_for_other_drug_is_rejected() -> None:
    with pytest.raises(ValidationError, match="another drug"):
        DoseFound(drug="robenacoxib", species=Species.CAT, doses=[dose()], source_ids=["s"])


def test_dose_found_needs_a_source() -> None:
    with pytest.raises(ValidationError):
        DoseFound(drug="meloxicam", species=Species.CAT, doses=[dose()], source_ids=[])


def test_result_cannot_be_both_dose_and_no_data() -> None:
    adapter: TypeAdapter[DoseFound | NoData] = TypeAdapter(PharmacologyResult)
    mixed = {
        "kind": "no_data",
        "drug": "meloxicam",
        "species": "cat",
        "reason": "none found",
        "doses": [dose().model_dump(mode="json")],
    }
    with pytest.raises(ValidationError):
        adapter.validate_python(mixed)
    assert isinstance(adapter.validate_python({k: v for k, v in mixed.items() if k != "doses"}), NoData)


# --- provenance -------------------------------------------------------------------------------


def test_child_evidence_must_be_listed_in_source_ids() -> None:
    with pytest.raises(ValidationError, match="not listed"):
        ChildResult(
            child=ChildName.LITERATURE,
            evidence=[Evidence(source_id="s9", text="t", score=0.5)],
            source_ids=["s1"],
            confidence=0.5,
        )


def test_citation_page_order_is_checked() -> None:
    with pytest.raises(ValidationError):
        citation(pdf_page_start=10, pdf_page_end=9)


# --- responses ------------------------------------------------------------------------------


def test_answer_without_citations_is_rejected() -> None:
    with pytest.raises(ValidationError):
        AnswerResponse(trace_id=uuid4(), answer="Meloxicam is safe [1].", citations=[], confidence=0.9)


def test_answer_without_markers_is_rejected() -> None:
    with pytest.raises(ValidationError, match="markers"):
        AnswerResponse(trace_id=uuid4(), answer="Meloxicam is safe.", citations=[citation()], confidence=0.9)


def test_answer_marker_pointing_nowhere_is_rejected() -> None:
    with pytest.raises(ValidationError, match="do not match"):
        AnswerResponse(
            trace_id=uuid4(), answer="Claim [1]. Claim [2].", citations=[citation()], confidence=0.9
        )


def test_unreferenced_citation_is_rejected() -> None:
    with pytest.raises(ValidationError, match="never referenced"):
        AnswerResponse(
            trace_id=uuid4(), answer="Claim [1].", citations=[citation(), citation()], confidence=0.9
        )


@pytest.mark.parametrize("confidence", [-0.1, 1.1])
def test_confidence_outside_0_to_1_is_rejected(confidence: float) -> None:
    with pytest.raises(ValidationError):
        AnswerResponse(trace_id=uuid4(), answer="Claim [1].", citations=[citation()], confidence=confidence)


def test_response_union_round_trips_by_kind() -> None:
    adapter: TypeAdapter[Any] = TypeAdapter(QueryResponse)
    trace = uuid4()
    for response in (
        AnswerResponse(trace_id=trace, answer="Claim [1].", citations=[citation()], confidence=0.8),
        NoEvidenceResponse(trace_id=trace, message="Not covered by our sources."),
        BlockedResponse(trace_id=trace, reason=BlockedReason.VERIFIER_UNAVAILABLE, message="Try again."),
    ):
        assert adapter.validate_json(response.model_dump_json()) == response


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        NoEvidenceResponse(trace_id=uuid4(), message="x", answer="sneaked in")  # type: ignore[call-arg]
