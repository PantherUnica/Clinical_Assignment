"""What the citation verifier takes and returns (FR-013, AI-007, NFR-008).

A verdict either accepts a claim with no reasons, or rejects it with at least one. The verifier never
edits a claim.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import Field, model_validator

from vetai.contracts.common import Strict


class Passage(Strict):
    """A retrieved passage, as the verifier sees it."""

    source_id: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1)
    section: str | None = Field(default=None, max_length=300, description="Monograph or section heading")


class RejectReason(StrEnum):
    UNKNOWN_CITATION = "unknown_citation"
    INSTRUCTION_IN_SOURCE = "instruction_in_source"
    QUOTE_NOT_FOUND = "quote_not_found"
    QUANTITY_NOT_IN_QUOTE = "quantity_not_in_quote"
    UNIT_MISMATCH = "unit_mismatch"
    ROUTE_NOT_IN_QUOTE = "route_not_in_quote"
    FREQUENCY_NOT_IN_QUOTE = "frequency_not_in_quote"
    DRUG_NOT_IN_SOURCE = "drug_not_in_source"
    SPECIES_MISMATCH = "species_mismatch"
    SPECIES_NOT_BOUND = "species_not_bound"
    SPECIES_NOT_IN_SOURCE = "species_not_in_source"
    NEGATION_MISMATCH = "negation_mismatch"
    ADDED_CONTENT = "added_content"
    UNREADABLE_NUMBER = "unreadable_number"
    QUALIFIER_DROPPED = "qualifier_dropped"
    DOSE_NOT_BOUND = "dose_not_bound"
    NOT_ENTAILED = "not_entailed"
    UNCITED = "uncited"
    MUST_BE_QUOTED = "must_be_quoted"
    NO_CLEAR_CONTEXT = "no_clear_context"


class VerifierConfig(Strict):
    """Settings that change verdicts. Values are chosen on the development set only (P1-T08.1)."""

    min_coverage: float = Field(default=1.0, ge=0.0, le=1.0)
    dose_min_coverage: float = Field(default=1.0, ge=0.0, le=1.0)


class ClaimVerdict(Strict):
    claim_id: str
    verified: bool
    reasons: list[RejectReason]
    source_id: str | None = Field(default=None, description="Passage the quote was found in")
    quote_start: int | None = Field(default=None, ge=0, description="Offset in the original passage text")
    quote_end: int | None = Field(default=None, ge=0)
    coverage: float | None = Field(default=None, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _verdict_is_consistent(self) -> ClaimVerdict:
        if self.verified == bool(self.reasons):
            raise ValueError("an accepted claim has no reasons, and a rejected claim has at least one")
        if self.verified and self.source_id is None:
            raise ValueError("an accepted claim must say which passage supports it")
        if self.reasons != sorted(set(self.reasons)):
            raise ValueError("reasons must be unique and sorted")
        return self


class VerificationResult(Strict):
    verdicts: list[ClaimVerdict]
    verifier_version: str
    config_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

    def audit_payload(self) -> dict[str, Any]:
        """What the audit trail records: verdicts and versions, no claim or passage text."""
        return {
            "verifier_version": self.verifier_version,
            "config_hash": self.config_hash,
            "verdicts": [
                {
                    "claim_id": v.claim_id,
                    "verified": v.verified,
                    "reasons": [r.value for r in v.reasons],
                    "source_id": v.source_id,
                    "quote_span": [v.quote_start, v.quote_end] if v.quote_start is not None else None,
                }
                for v in self.verdicts
            ],
        }
