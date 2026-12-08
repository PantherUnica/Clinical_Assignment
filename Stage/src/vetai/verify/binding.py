"""Which species, routes and frequencies a dose in a passage applies to (decision P1-D3).

Within a clause, the dose amounts split the clause into regions. If the clause names a species before
its first dose ("Dogs: 1 mg/kg; ..."), species are read as coming first: each dose takes the species
named in the region just before it, or inherits from the dose before. Otherwise, if species come after
the doses ("1 mg/kg in dogs and 2 mg/kg in cats"), each dose takes the species named just after it, or
inherits from the dose after. If the clause names no species, the last species heading ("Dogs:") before
the clause applies. A plain mention in an earlier sentence never does.

Anything that could be read two ways is ambiguous, and an ambiguous binding rejects the claim.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from vetai.text.clinical import Quantity, Span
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


def _clause_of(prepared: PreparedPassage, span: Span) -> Span:
    for clause in prepared.clauses:
        if span.inside(clause.start, clause.end):
            return clause
    return Span(0, len(prepared.key))


def _regions(prepared: PreparedPassage, q: Quantity) -> tuple[list[Span], int]:
    """The regions between the dose amounts of q's clause, and q's index among those amounts."""
    clause = _clause_of(prepared, q.span)
    doses = [d for d in prepared.tokens.quantities if d.dose_like and d.span.inside(clause.start, clause.end)]
    k = doses.index(q)
    cuts = [clause.start, *[p for d in doses for p in (d.span.start, d.span.end)], clause.end]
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
    headings = [g for g in prepared.groups if g.heading and g.span.end <= regions[0].start]
    return Binding(headings[-1].species, False) if headings else _NONE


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
