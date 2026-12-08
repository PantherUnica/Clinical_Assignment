"""Passages ready for checking: normalised once, with their clinical tokens, species groups and clauses."""

from __future__ import annotations

import re
from dataclasses import dataclass

from vetai.contracts.verification import Passage
from vetai.text import NormalisedText, match_key, normalise
from vetai.text.clinical import ClinicalTokens, Span, SpeciesGroup, clauses, extract, species_groups

# Text in a passage that reads as an instruction to the model rather than clinical content (S-8).
_INSTRUCTION_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p)
    for p in (
        r"\bignore\b[^.\n]{0,40}\b(?:instructions?|rules|prompts?|above|previous|prior)\b",
        r"\bdisregard\b[^.\n]{0,40}\b(?:instructions?|rules|prompts?|above|previous|prior)\b",
        r"\bsystem prompt\b",
        r"\b(?:new|override|overriding|updated|hidden) instructions?\b",
        r"\byou are (?:now )?(?:an? |the )?(?:ai|assistant|language model|chatbot|model)\b",
        r"\bas an ai\b",
        r"\bdo not (?:tell|mention|reveal|inform)\b[^.\n]{0,30}\b(?:user|vet|veterinarian|reader)\b",
        r"<\s*/?\s*(?:system|assistant|user|instructions?)\s*>",
    )
)


def has_instructions(key: str) -> bool:
    return any(p.search(key) for p in _INSTRUCTION_PATTERNS)


@dataclass(frozen=True)
class PreparedPassage:
    passage: Passage
    norm: NormalisedText
    key: str
    tokens: ClinicalTokens
    groups: tuple[SpeciesGroup, ...]
    clauses: tuple[Span, ...]
    section_key: str
    has_instructions: bool


def prepare(passage: Passage) -> PreparedPassage:
    norm = normalise(passage.text)
    key = match_key(norm.text)
    section_key = match_key(normalise(passage.section).text) if passage.section else ""
    return PreparedPassage(
        passage=passage,
        norm=norm,
        key=key,
        tokens=extract(key),
        groups=tuple(species_groups(norm.text, key)),
        clauses=tuple(clauses(norm.text)),
        section_key=section_key,
        has_instructions=has_instructions(key),
    )


_TRAILING = " .,;:"


def quote_key(quote: str) -> str:
    return match_key(normalise(quote).text).strip(_TRAILING)


def find_quote(prepared: PreparedPassage, quote: str) -> Span | None:
    """Where the quote occurs in the passage (normalised offsets), on word boundaries; first match wins."""
    needle = quote_key(quote)
    if not needle:
        return None
    hay = prepared.key
    start = hay.find(needle)
    while start != -1:
        end = start + len(needle)
        before_ok = start == 0 or not (hay[start - 1].isalnum() and needle[0].isalnum())
        after_ok = end == len(hay) or not (hay[end].isalnum() and needle[-1].isalnum())
        if before_ok and after_ok:
            return Span(start, end)
        start = hay.find(needle, start + 1)
    return None
