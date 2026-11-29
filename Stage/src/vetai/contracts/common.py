"""Building blocks shared by all contracts."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class Strict(BaseModel):
    """Base for every contract: immutable, and unknown fields are an error rather than ignored."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)


class Species(StrEnum):
    """Species the product answers for. V1 covers dogs and cats only (assumption A-1, decision ST-2).

    Adding a species is a clinical change: it needs its own safety validation (Master PRD §C, Phase 5).
    """

    DOG = "dog"
    CAT = "cat"
