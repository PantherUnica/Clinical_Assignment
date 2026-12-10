"""Building claim sets from saved PoC claims (P1-T02.1): choosing a quote, and splitting by chapter.

PoC claims carry no quote, so one is chosen by code: the shortest run of passage clauses that holds the
most of the claim. That is what a careful synthesis step would quote, so a rejection measured this way
is the verifier's cost plus the cost of quoting badly, never less.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping

from vetai.contracts import Claim, Species
from vetai.text import match_key, normalise
from vetai.text.clinical import Span, clauses, content_words, extract, species_mentions

MAX_QUOTE_CLAUSES = 4
MAX_QUOTE_CHARS = 1_500
HELD_OUT_SHARE = 0.3


def _features(key: str) -> set[str]:
    tokens = extract(key)
    return {
        *content_words(key),
        *(f"species:{m.species}" for m in species_mentions(key)),
        *(f"quantity:{q.values}:{q.unit}" for q in tokens.quantities),
        *(f"route:{r.route}" for r in tokens.routes),
        *(f"frequency:{f.hours}" for f in tokens.frequencies),
    }


def pick_quote(claim_text: str, passage_text: str) -> tuple[str, float]:
    """The passage's best quote for the claim, verbatim, and the share of the claim it holds."""
    wanted = _features(match_key(normalise(claim_text).text))
    norm = normalise(passage_text)
    key = match_key(norm.text)
    parts = clauses(norm.text)
    best: tuple[float, int, int, Span] | None = None
    for first in range(len(parts)):
        for last in range(first, min(first + MAX_QUOTE_CLAUSES, len(parts))):
            span = Span(parts[first].start, parts[last].end)
            length = span.end - span.start
            if length > MAX_QUOTE_CHARS and last > first:
                break
            share = len(wanted & _features(key[span.start : span.end])) / (len(wanted) or 1)
            candidate = (-share, length, span.start, span)
            if best is None or candidate[:3] < best[:3]:
                best = candidate
    if best is None:
        raise ValueError("the passage has no text to quote")
    start, end = norm.original_span(best[3].start, best[3].end)
    return passage_text[start:end].strip(), -best[0]


def claim_species(text: str) -> Species | None:
    """The one product species the claim names, or None. Never inferred from anything else."""
    named = {m.species for m in species_mentions(match_key(normalise(text).text))}
    return Species(next(iter(named))) if named in ({"dog"}, {"cat"}) else None


def build_claim(claim_id: str, text: str, quote: str, source_id: str) -> Claim:
    return Claim(
        claim_id=claim_id, text=text, quote=quote, source_ids=[source_id], species=claim_species(text)
    )


def connected_groups(items: Mapping[str, Iterable[str]]) -> dict[str, str]:
    """Item -> group name, where items sharing any key are in one group (named after its first key)."""
    parent: dict[str, str] = {}

    def find(key: str) -> str:
        while parent.setdefault(key, key) != key:
            key = parent[key]
        return key

    keys = {item: sorted(set(ks)) for item, ks in items.items()}
    for ks in keys.values():
        for other in ks[1:]:
            low, high = sorted((find(ks[0]), find(other)))
            parent[high] = low
    return {item: find(ks[0]) for item, ks in keys.items()}


def is_held_out(group: str, seed: str, share: float = HELD_OUT_SHARE) -> bool:
    """A fixed, seeded choice per group: the same on every run and every machine."""
    digest = hashlib.sha256(f"{seed}:{group}".encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64 < share
