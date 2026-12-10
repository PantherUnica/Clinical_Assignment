"""Passages ready for checking: normalised once, with their clinical tokens, species groups and clauses."""

from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import pairwise

from vetai.contracts.verification import Passage
from vetai.text import NormalisedText, match_key, normalise
from vetai.text.clinical import (
    ClinicalTokens,
    Span,
    SpeciesGroup,
    blank,
    clauses,
    extract,
    forbidding_scope,
    species_groups,
)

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
    plain: str  # the key with doses, routes, frequencies and species blanked out: the other words
    tokens: ClinicalTokens
    groups: tuple[SpeciesGroup, ...]
    clauses: tuple[Span, ...]
    forbidding: tuple[bool, ...]  # for each clause, whether it sits under "Contraindications" or similar
    segments: tuple[Span, ...]  # clauses, cut again at each species heading: where a dose's scope is read
    section_key: str
    has_instructions: bool


def _segments(parts: list[Span], groups: list[SpeciesGroup]) -> list[Span]:
    headings = [g.span.start for g in groups if g.heading]
    out: list[Span] = []
    for part in parts:
        cuts = [part.start, *(h for h in headings if part.start < h < part.end), part.end]
        out += [Span(a, b) for a, b in pairwise(cuts)]
    return out


def prepare(passage: Passage) -> PreparedPassage:
    norm = normalise(passage.text)
    key = match_key(norm.text)
    section_key = match_key(normalise(passage.section).text) if passage.section else ""
    groups = species_groups(norm.text, key)
    parts = clauses(norm.text)
    tokens = extract(key)
    return PreparedPassage(
        passage=passage,
        norm=norm,
        key=key,
        plain=blank(key, [*tokens.spans, *(g.span for g in groups)]),
        tokens=tokens,
        groups=tuple(groups),
        clauses=tuple(parts),
        forbidding=tuple(forbidding_scope(norm.text, parts)),
        segments=tuple(_segments(parts, groups)),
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
