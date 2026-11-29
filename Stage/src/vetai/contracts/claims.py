"""Internal contracts: claims, doses, child-agent returns and pharmacology results.

Safety properties enforced here, at the type level (SAF-002, FR-010, AI-003):
  - a dose always names its species; a claim carrying a dose must agree with that species;
  - a pharmacology result is either doses for one confirmed species, or an explicit no_data, never both;
  - every piece of evidence a child returns is listed in its source_ids (provenance is never lost).
"""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field, model_validator

from vetai.contracts.common import Species, Strict


class DoseUnit(StrEnum):
    MG_PER_KG = "mg/kg"
    MCG_PER_KG = "mcg/kg"
    MG_PER_M2 = "mg/m2"
    ML_PER_KG = "mL/kg"
    IU_PER_KG = "IU/kg"
    MG_PER_ANIMAL = "mg/animal"
    MCG_PER_ANIMAL = "mcg/animal"
    ML_PER_ANIMAL = "mL/animal"


class Route(StrEnum):
    PO = "PO"
    IV = "IV"
    IM = "IM"
    SC = "SC"
    TOPICAL = "topical"
    OPHTHALMIC = "ophthalmic"
    OTIC = "otic"
    INHALED = "inhaled"
    RECTAL = "rectal"
    TRANSDERMAL = "transdermal"
    INTRANASAL = "intranasal"


class DoseStatement(Strict):
    """One dose exactly as a source states it. Never computed, estimated or borrowed across species."""

    drug: str = Field(min_length=1, max_length=200)
    species: Species
    amount_min: Decimal = Field(gt=0)
    amount_max: Decimal | None = Field(default=None, gt=0)
    unit: DoseUnit
    route: Route
    frequency: str | None = Field(default=None, max_length=100)
    duration: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _range(self) -> DoseStatement:
        if self.amount_max is not None and self.amount_max < self.amount_min:
            raise ValueError("amount_max is smaller than amount_min")
        return self


class Claim(Strict):
    """A single statement extracted from evidence, with the exact quote that supports it."""

    claim_id: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=2_000)
    quote: str = Field(min_length=1, max_length=4_000, description="Verbatim text from the cited passage")
    source_ids: list[str] = Field(min_length=1)
    species: Species | None = None
    dose: DoseStatement | None = None

    @model_validator(mode="after")
    def _dose_needs_matching_species(self) -> Claim:
        if self.dose is not None:
            if self.species is None:
                raise ValueError("a claim with a dose must state its species")
            if self.dose.species != self.species:
                raise ValueError("the dose species does not match the claim species")
        return self


class Evidence(Strict):
    source_id: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1)
    score: float = Field(ge=0.0, le=1.0)


class ChildName(StrEnum):
    """DAT children (ADR-005). Citation verification is a post-synthesis gate, never a child (C-1)."""

    CLINICAL_REASONING = "clinical_reasoning"
    LITERATURE = "literature"
    ONTOLOGY = "ontology"
    PHARMACOLOGY = "pharmacology"
    INTERNAL_MEDICINE = "internal_medicine"
    PROVENANCE = "provenance"


class ChildResult(Strict):
    """What a child returns to the Root, and only to the Root.

    Shape from the PRD: {evidence[], source_ids[], confidence, metadata}.
    """

    child: ChildName
    evidence: list[Evidence]
    source_ids: list[str]
    confidence: float = Field(ge=0.0, le=1.0)
    metadata: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _evidence_is_listed(self) -> ChildResult:
        missing = {e.source_id for e in self.evidence} - set(self.source_ids)
        if missing:
            raise ValueError(f"evidence cites sources not listed in source_ids: {sorted(missing)}")
        return self


class DoseFound(Strict):
    kind: Literal["dose"] = "dose"
    drug: str = Field(min_length=1, max_length=200)
    species: Species
    doses: list[DoseStatement] = Field(min_length=1)
    source_ids: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _all_doses_match(self) -> DoseFound:
        for dose in self.doses:
            if dose.species != self.species:
                raise ValueError("a dose for another species cannot be returned for this species")
            if dose.drug.casefold() != self.drug.casefold():
                raise ValueError("a dose for another drug cannot be returned for this drug")
        return self


class NoData(Strict):
    """No reliable species-specific data. The answer must say so and show no dose (FR-010)."""

    kind: Literal["no_data"] = "no_data"
    drug: str = Field(min_length=1, max_length=200)
    species: Species
    reason: str = Field(min_length=1, max_length=500)


PharmacologyResult = Annotated[DoseFound | NoData, Field(discriminator="kind")]
