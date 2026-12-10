"""Which species, routes and frequencies a dose in a passage applies to (decision P1-D3).

A species heading ("Dogs:") starts a new segment, so it never reaches back to the dose before it.
Within a segment, the dose amounts split it into regions. If the clause names a species before
its first dose ("Dogs: 1 mg/kg; ..."), species are read as coming first: each dose takes the species
named in the region just before it, or inherits from the dose before. Otherwise, if species come after
the doses ("1 mg/kg in dogs and 2 mg/kg in cats"), each dose takes the species named just after it, or
inherits from the dose after. If the segment names no species, the last species heading before it applies,
unless it is far back or another species was mentioned since. A plain mention in an earlier sentence never
sets the scope.

Anything that could be read two ways is ambiguous, and an ambiguous binding rejects the claim.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from vetai.text.clinical import Quantity, Span, content_words, qualifiers
from vetai.verify.prepare import PreparedPassage


@dataclass(frozen=True)
class Binding:
    values: frozenset[str] | None
    ambiguous: bool

    @property
    def usable(self) -> bool:
        return self.values is not None and not self.ambiguous


_NONE = Binding(None, False)
_AMBIGUOUS = Binding(None, True)

# A heading further back than this many characters probably belongs to another drug or section.
HEADING_REACH = 400


def _segment_of(prepared: PreparedPassage, span: Span) -> Span:
    for segment in prepared.segments:
        if span.inside(segment.start, segment.end):
            return segment
    return Span(0, len(prepared.key))


def _regions(prepared: PreparedPassage, q: Quantity) -> tuple[list[Span], int]:
    """The regions between the dose amounts of q's segment, and q's index among those amounts."""
    part = _segment_of(prepared, q.span)
    doses = [d for d in prepared.tokens.quantities if d.dose_like and d.span.inside(part.start, part.end)]
    k = doses.index(q)
    cuts = [part.start, *[p for d in doses for p in (d.span.start, d.span.end)], part.end]
    regions = [Span(cuts[2 * i], cuts[2 * i + 1]) for i in range(len(doses) + 1)]
    return regions, k


def _species_in(prepared: PreparedPassage, region: Span) -> Binding:
    found = {g.species for g in prepared.groups if g.span.inside(region.start, region.end)}
    if not found:
        return _NONE
    if len(found) > 1:
        return _AMBIGUOUS
    return Binding(next(iter(found)), False)


def _directional(found: list[Binding], k: int) -> Binding | None:
    """Bind dose k from per-region findings. None when the clause names nothing at all."""
    named = [b.values is not None or b.ambiguous for b in found]
    last = len(found) - 1
    if named[0]:  # named before their doses
        for i in range(k, -1, -1):
            if named[i]:
                own = found[i]
                if own.usable and k + 1 == last and named[last] and found[last] != own:
                    return _AMBIGUOUS  # "Dogs ... 20 mg/kg ... in cats"
                return own
        return _NONE
    if any(named[1:]):  # named after their doses
        for i in range(k + 1, last + 1):
            if named[i]:
                return found[i]
        return _NONE
    return None


def species_scope(prepared: PreparedPassage, q: Quantity) -> Binding:
    regions, k = _regions(prepared, q)
    bound = _directional([_species_in(prepared, r) for r in regions], k)
    if bound is not None:
        return bound
    earlier = [g for g in prepared.groups if g.span.end <= regions[0].start]
    headings = [g for g in earlier if g.heading]
    if not headings or q.span.start - headings[-1].span.end > HEADING_REACH:
        return _NONE
    since = [g for g in earlier if g.span.start > headings[-1].span.start]
    if any(g.species != headings[-1].species for g in since):
        return _AMBIGUOUS
    return Binding(headings[-1].species, False)


def dose_qualifiers(prepared: PreparedPassage, q: Quantity) -> frozenset[str]:
    """Qualifiers such as "loading" or "puppies" that the source puts on this dose."""
    regions, k = _regions(prepared, q)
    around = [regions[k], regions[k + 1]] if k + 2 == len(regions) else [regions[k]]
    return frozenset().union(*(qualifiers(prepared.key[r.start : r.end]) for r in around))


def dose_words(prepared: PreparedPassage, q: Quantity) -> tuple[set[str], set[str]]:
    """The words that go with dose q, and those a claim about it must keep.

    In "alpha 2 mg/kg and beta 5 mg/kg", beta goes with the second dose only, and a claim about the second
    dose must say beta. In "2 mg/kg for pain, 5 mg/kg for seizures", pain goes with the first dose only.
    """
    regions, k = _regions(prepared, q)
    words = [content_words(prepared.plain[r.start : r.end]) for r in regions]
    if len(words) == 2:
        return words[0] | words[1], set()
    if not words[0]:  # words come after their dose
        return words[k + 1], set()
    own = words[0] | words[k] if not words[-1] else set(words[0])
    if k + 2 == len(words):
        own |= words[-1]
    return own, (words[k] if k else set())


def words_free_of_doses(prepared: PreparedPassage, quote: Span) -> set[str]:
    """Words of the quote that stand in no dose's segment, such as a drug name on the line above."""
    doses = [q for q in prepared.tokens.quantities if q.dose_like]
    free: set[str] = set()
    for segment in prepared.segments:
        start, end = max(segment.start, quote.start), min(segment.end, quote.end)
        if start < end and not any(q.span.inside(segment.start, segment.end) for q in doses):
            free |= content_words(prepared.plain[start:end])
    return free


def _items_in(spans: Sequence[tuple[str, Span]], region: Span) -> Binding:
    values = frozenset(value for value, span in spans if span.inside(region.start, region.end))
    return Binding(values, False) if values else _NONE


def attributes(prepared: PreparedPassage, q: Quantity, kind: str) -> Binding:
    """Routes ("route") or frequencies ("frequency") bound to dose q, read in the same direction as
    species: "i.v. 0.01 mg/kg" binds forward, "0.01 mg/kg i.v." binds backward."""
    if kind == "route":
        items = [(r.route, r.span) for r in prepared.tokens.routes]
    elif kind == "frequency":
        items = [(f.hours, f.span) for f in prepared.tokens.frequencies]
    else:
        raise ValueError(f"unknown attribute kind {kind!r}")
    regions, k = _regions(prepared, q)
    bound = _directional([_items_in(items, r) for r in regions], k)
    return bound if bound is not None else Binding(frozenset(), False)
