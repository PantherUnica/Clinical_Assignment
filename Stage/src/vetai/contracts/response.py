"""The query request and every response the vet can receive (FR-015, correction C-2).

Responses are a closed set, told apart by `kind`:
  answer               a cited answer with confidence and flags
  needs_clarification  the system needs the vet to confirm something (usually species) before going on
  out_of_scope         not a clinical question this product answers
  no_evidence          nothing in our sources supports an answer; nothing is made up
  blocked              a safety component (verifier, safety layer, audit) is unavailable: fail closed
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from vetai.contracts.common import Species, Strict
from vetai.contracts.evidence import Citation

CITATION_MARKER = re.compile(r"\[(\d{1,3})\]")


class QueryRequest(Strict):
    question: str = Field(min_length=3, max_length=20_000)
    species: Species | None = None
    case_id: UUID | None = None

    @field_validator("question")
    @classmethod
    def _valid_text(cls, value: str) -> str:
        try:
            value.encode("utf-8")  # lone surrogates cannot be stored, hashed or audited
        except UnicodeEncodeError as exc:
            raise ValueError("question contains characters that are not valid text") from exc
        if any(ord(c) < 32 and c not in "\t\n\r" for c in value):
            raise ValueError("question contains control characters")
        return value


class Flag(StrEnum):
    LIMITED_EVIDENCE = "limited_evidence"
    CONFLICTING_EVIDENCE = "conflicting_evidence"
    PARTIAL_EVIDENCE = "partial_evidence"
    NO_SPECIES_DOSING = "no_species_dosing"
    UNMAPPED_TERMS = "unmapped_terms"
    SOURCE_UNAVAILABLE = "source_unavailable"
    UNLICENSED_SOURCES = "unlicensed_sources"


class SoapDraft(Strict):
    """Draft note built from a verified answer. Never saved without vet review (SAF-006, Phase 5)."""

    subjective: str
    objective: str
    assessment: str
    plan: str
    citations: list[Citation] = Field(min_length=1)


class _Base(Strict):
    trace_id: UUID


class AnswerResponse(_Base):
    """Every factual sentence carries markers like [1] that point into `citations` (1-based)."""

    kind: Literal["answer"] = "answer"
    answer: str = Field(min_length=1)
    citations: list[Citation] = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    flags: list[Flag] = Field(default_factory=list)
    soap: SoapDraft | None = None

    @model_validator(mode="after")
    def _markers_match_citations(self) -> AnswerResponse:
        used = {int(n) for n in CITATION_MARKER.findall(self.answer)}
        if not used:
            raise ValueError("an answer must cite its sources with markers like [1]")
        out_of_range = sorted(n for n in used if not 1 <= n <= len(self.citations))
        if out_of_range:
            raise ValueError(f"citation markers {out_of_range} do not match any citation")
        unused = sorted(set(range(1, len(self.citations) + 1)) - used)
        if unused:
            raise ValueError(f"citations {unused} are listed but never referenced in the answer")
        return self


class ClarificationResponse(_Base):
    kind: Literal["needs_clarification"] = "needs_clarification"
    question: str = Field(min_length=1)
    options: list[str] = Field(min_length=2)


class OutOfScopeResponse(_Base):
    kind: Literal["out_of_scope"] = "out_of_scope"
    reason: str = Field(min_length=1)


class NoEvidenceResponse(_Base):
    kind: Literal["no_evidence"] = "no_evidence"
    message: str = Field(min_length=1)
    flags: list[Flag] = Field(default_factory=list)


class BlockedReason(StrEnum):
    VERIFIER_UNAVAILABLE = "verifier_unavailable"
    SAFETY_UNAVAILABLE = "safety_unavailable"
    AUDIT_UNAVAILABLE = "audit_unavailable"
    MODEL_UNAVAILABLE = "model_unavailable"
    INTERNAL_ERROR = "internal_error"


class BlockedResponse(_Base):
    kind: Literal["blocked"] = "blocked"
    reason: BlockedReason
    message: str = Field(min_length=1)


QueryResponse = Annotated[
    AnswerResponse | ClarificationResponse | OutOfScopeResponse | NoEvidenceResponse | BlockedResponse,
    Field(discriminator="kind"),
]
