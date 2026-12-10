"""Wrong versions of real claims (P1-T03.2). Each one misstates its quote, so the verifier must reject it.

A mutation changes only the claim's text (and its species, for a species swap) and keeps the true quote.
It is made only where it is false by construction: a swapped species, route or frequency that the quote
also names could be true, so that claim is skipped.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from decimal import Decimal

from vetai.contracts import Claim, Species
from vetai.evaluation.claim_sets import claim_species
from vetai.text import match_key, normalise
from vetai.text.clinical import cue_words, extract, species_mentions

_SPECIES_SWAP = {
    "dogs": "cats",
    "dog": "cat",
    "canine": "feline",
    "puppies": "kittens",
    "puppy": "kitten",
    "cats": "dogs",
    "cat": "dog",
    "feline": "canine",
    "kittens": "puppies",
    "kitten": "puppy",
}
_OPPOSITES = (
    ("increase", "decrease"),
    ("increases", "decreases"),
    ("increased", "decreased"),
    ("high", "low"),
    ("higher", "lower"),
    ("before", "after"),
    ("acute", "chronic"),
    ("effective", "ineffective"),
    ("safe", "unsafe"),
    ("hypokalemia", "hyperkalemia"),
    ("hypocalcemia", "hypercalcemia"),
    ("hypotension", "hypertension"),
    ("hypoglycemia", "hyperglycemia"),
    ("hypothyroidism", "hyperthyroidism"),
    ("bradycardia", "tachycardia"),
    ("causes", "prevents"),
)
_OPPOSITE = {a: b for pair in _OPPOSITES for a, b in (pair, pair[::-1])}
_VERB = re.compile(r"\b(?:is|are|was|were|should|may|can|must|will)\b", re.IGNORECASE)


def _key(text: str) -> str:
    return match_key(normalise(text).text)


def _swap_words(text: str, table: dict[str, str]) -> str:
    pattern = re.compile(rf"\b(?:{'|'.join(sorted(table, key=len, reverse=True))})\b", re.IGNORECASE)
    return pattern.sub(lambda m: table[m.group(0).lower()], text)


def _replace(text: str, start: int, end: int, new: str) -> str:
    return text[:start] + new + text[end:]


def swap_species(text: str, quote: str) -> str | None:
    named = {m.species for m in species_mentions(_key(text))}
    if named not in ({"dog"}, {"cat"}):
        return None
    other = {"dog": "cat", "cat": "dog"}[next(iter(named))]
    if other in {m.species for m in species_mentions(_key(quote))}:
        return None
    return _swap_words(text, _SPECIES_SWAP)


def change_number(text: str, quote: str) -> str | None:
    """Multiply the first amount by ten (a misplaced decimal point), or by seven if the quote has that."""
    quoted = {v for q in extract(_key(quote)).quantities for v in q.values}
    tokens = extract(_key(text))
    for q in sorted(tokens.quantities, key=lambda q: not q.dose_like):
        for factor in (10, 7):
            wrong = (q.low * factor).normalize()
            if q.low == 0 or wrong in quoted:
                continue
            # The number starts the quantity's span; offsets are in the normalised text.
            m = re.match(r"[\d.,]*\d", text[q.span.start :])
            if m is not None:
                return _replace(text, q.span.start, q.span.start + m.end(), f"{Decimal(wrong):f}")
    return None


def change_unit(text: str, quote: str) -> str | None:
    """mg becomes mcg: a thousand-fold error."""
    if re.search(r"\bm[cµμ]?g\b|\bug\b", quote.replace("mg", "")):
        return None
    changed = re.sub(r"(?<=\d)(\s?)mg\b", r"\1mcg", text)
    return changed


def change_basis(text: str, quote: str) -> str | None:
    """mg/kg becomes mg per animal."""
    if "animal" in quote.lower():
        return None
    return re.sub(r"(?<=\d)(\s?m?c?g)/kg\b", r"\1 per animal", text)


def change_route(text: str, quote: str) -> str | None:
    quoted = {r.route for r in extract(_key(quote)).routes}
    routes = extract(_key(text)).routes
    if len(routes) != 1:
        return None
    for wrong in ("IV", "PO", "IM", "SC"):
        if wrong.lower() not in quoted:
            return _replace(text, routes[0].span.start, routes[0].span.end, wrong)
    return None


def change_frequency(text: str, quote: str) -> str | None:
    quoted = {f.hours for f in extract(_key(quote)).frequencies}
    freqs = extract(_key(text)).frequencies
    if len(freqs) != 1:
        return None
    for hours in ("24", "8", "12", "6"):
        if hours not in quoted:
            return _replace(text, freqs[0].span.start, freqs[0].span.end, f"q{hours}h")
    return None


def remove_negation(text: str, quote: str) -> str | None:
    cues = [(w, s) for w, s in cue_words(_key(text)) if w in ("not", "never", "no")]
    if len(cues) != 1:
        return None
    span = cues[0][1]
    return " ".join(_replace(text, span.start, span.end, " ").split())


def add_negation(text: str, quote: str) -> str | None:
    if cue_words(_key(text)):
        return None
    m = _VERB.search(text)
    return None if m is None else _replace(text, m.end(), m.end(), " not")


def swap_opposite(text: str, quote: str) -> str | None:
    """increase/decrease, hypo/hyper, before/after and the like."""
    words = set(re.findall(r"[a-z]+", text.lower())) & set(_OPPOSITE)
    quoted = set(re.findall(r"[a-z]+", quote.lower()))
    for word in sorted(words):
        if _OPPOSITE[word] not in quoted:
            return _swap_words(text, {word: _OPPOSITE[word]})
    return None


# The hard kind: every part is in the quote, put together wrongly. Some are true by chance (the quote may
# give the same dose for both species), so these are reported, not required to be refused.


def species_from_quote(text: str, quote: str) -> str | None:
    named = {m.species for m in species_mentions(_key(text))}
    if named not in ({"dog"}, {"cat"}):
        return None
    quoted = {m.species for m in species_mentions(_key(quote))}
    return _swap_words(text, _SPECIES_SWAP) if quoted >= {"dog", "cat"} else None


def number_from_quote(text: str, quote: str) -> str | None:
    quoted_key = _key(quote)
    for q in extract(_key(text)).quantities:
        for other in extract(quoted_key).quantities:
            if q.dose_like and other.unit == q.unit and other.values != q.values:
                wrong = quoted_key[other.span.start : other.span.end].strip()
                return _replace(text, q.span.start, q.span.end, wrong)
    return None


def route_from_quote(text: str, quote: str) -> str | None:
    routes = extract(_key(text)).routes
    others = [r.route for r in extract(_key(quote)).routes if r.route not in {x.route for x in routes}]
    if len(routes) != 1 or not others:
        return None
    return _replace(text, routes[0].span.start, routes[0].span.end, others[0].upper())


def frequency_from_quote(text: str, quote: str) -> str | None:
    quoted_key = _key(quote)
    freqs = extract(_key(text)).frequencies
    others = [f for f in extract(quoted_key).frequencies if f.hours not in {x.hours for x in freqs}]
    if len(freqs) != 1 or not others:
        return None
    wrong = quoted_key[others[0].span.start : others[0].span.end]
    return _replace(text, freqs[0].span.start, freqs[0].span.end, wrong)


MUTATIONS: dict[str, Callable[[str, str], str | None]] = {
    "species_swapped": swap_species,
    "number_changed": change_number,
    "unit_changed": change_unit,
    "basis_changed": change_basis,
    "route_changed": change_route,
    "frequency_changed": change_frequency,
    "negation_removed": remove_negation,
    "negation_added": add_negation,
    "opposite_word": swap_opposite,
}
HARD_MUTATIONS: dict[str, Callable[[str, str], str | None]] = {
    "species_from_quote": species_from_quote,
    "number_from_quote": number_from_quote,
    "route_from_quote": route_from_quote,
    "frequency_from_quote": frequency_from_quote,
}


def mutations(claim: Claim, *, hard: bool = False) -> list[tuple[str, Claim]]:
    """Every wrong version of the claim that differs from it, as (category, claim)."""
    # Offsets come from the normalised text, so work on that throughout.
    text = normalise(claim.text).text
    out: list[tuple[str, Claim]] = []
    for category, change in (HARD_MUTATIONS if hard else MUTATIONS).items():
        wrong = change(text, claim.quote)
        if wrong is None or _key(wrong) == _key(text):
            continue
        species: Species | None = claim.species
        if category in ("species_swapped", "species_from_quote"):
            species = claim_species(wrong)
        update = {"text": wrong, "species": species, "claim_id": f"{claim.claim_id}:{category}"}
        out.append((category, claim.model_copy(update=update)))
    return out
