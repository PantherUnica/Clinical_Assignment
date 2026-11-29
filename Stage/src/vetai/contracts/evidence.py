"""Citations: the link from a claim to the exact passage that supports it (AI-002, NFR-009)."""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import Field, model_validator

from vetai.contracts.common import Strict


class LicenceStatus(StrEnum):
    """Whether the source may be used in the product (DP-006). See Stage/docs/licences.md."""

    CLEARED = "cleared"
    NOT_CLEARED = "not_cleared"
    UNKNOWN = "unknown"


class Citation(Strict):
    """Where a claim comes from, precise enough for the vet to open the page and read the passage."""

    source_id: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=300)
    edition: str | None = Field(default=None, max_length=100)
    chapter: str | None = Field(default=None, max_length=300)
    section: str | None = Field(default=None, max_length=300)
    pdf_page_start: int = Field(ge=1)
    pdf_page_end: int = Field(ge=1)
    printed_page: str | None = Field(default=None, max_length=20)
    quote: str = Field(min_length=1, max_length=4_000, description="Exact text of the supporting passage")
    published: date | None = Field(default=None, description="Shown so the vet can judge currency (AI-009)")
    licence: LicenceStatus

    @model_validator(mode="after")
    def _page_order(self) -> Citation:
        if self.pdf_page_end < self.pdf_page_start:
            raise ValueError("pdf_page_end is before pdf_page_start")
        return self
