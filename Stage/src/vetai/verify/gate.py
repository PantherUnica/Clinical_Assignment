"""The citation-verification gate (FR-013, AI-007, NFR-008; decision P1-D1).

For each claim, in a fixed order:
  1. Source: every cited passage was retrieved; none holds instruction-like text.
  2. Quote: the claim's quote occurs in a cited passage, after normalisation.
  3. Facts: every quantity in the claim (text and structured dose) is in the quote with the same values
     and unit; dose routes, frequencies and species are the ones the passage binds to that dose; a
     structured dose names a drug the passage names.
  4. Polarity: each claim clause has the same negation polarity as the quote clause it matches.
  5. Added content: the claim's other words are found in the quote (or the section heading).

Layers 3 to 5 need the quote's position, so they run only when layer 2 found it. Every reason found is
reported. Pure code: no model, no network, no clock, no randomness.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass

from vetai.contracts import Claim
from vetai.contracts.verification import (
    ClaimVerdict,
    Passage,
    RejectReason,
    VerificationResult,
    VerifierConfig,
)
from vetai.text import match_key, normalise
from vetai.text.clinical import (
    CONTRACT_ROUTES,
    CONTRACT_UNITS,
    Quantity,
    Span,
    blank,
    clauses,
    content_words,
    extract,
    parse_frequency,
    polarity,
    species_mentions,
)
from vetai.verify.binding import attributes, species_scope
from vetai.verify.prepare import PreparedPassage, find_quote, prepare

VERIFIER_VERSION = "2.0.0"


def config_hash(config: VerifierConfig) -> str:
    body = json.dumps({"version": VERIFIER_VERSION, "config": config.model_dump(mode="json")}, sort_keys=True)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def verify_claims(
    claims: Sequence[Claim], passages: Sequence[Passage], config: VerifierConfig | None = None
) -> VerificationResult:
    """Verdicts for the claims, in input order, against the retrieved passages."""
    config = config or VerifierConfig()
    prepared: dict[str, PreparedPassage] = {}
    for passage in passages:
        if passage.source_id in prepared:
            raise ValueError(f"passage {passage.source_id!r} was given twice")
        prepared[passage.source_id] = prepare(passage)
    return VerificationResult(
        verdicts=[_verify(claim, prepared, config) for claim in claims],
        verifier_version=VERIFIER_VERSION,
        config_hash=config_hash(config),
    )


@dataclass(frozen=True)
class _ClaimView:
    claim: Claim
    key: str
    quantities: tuple[Quantity, ...]
    routes: frozenset[str]
    frequencies: frozenset[str]
    raw_frequency: str | None
    species: frozenset[str]
    words: frozenset[str]

    @property
    def has_dose(self) -> bool:
        return self.claim.dose is not None or any(q.dose_like for q in self.quantities)


def _view(claim: Claim) -> _ClaimView:
    key = match_key(normalise(claim.text).text)
    tokens = extract(key)
    found = list(tokens.quantities)
    routes = {r.route for r in tokens.routes}
    freqs = {f.hours for f in tokens.frequencies}
    raw_frequency = None
    mentions = species_mentions(key)
    species = {m.species for m in mentions}
    if claim.species is not None:
        species.add(claim.species.value)
    dose = claim.dose
    if dose is not None:
        species.add(dose.species.value)
        found.append(Quantity(dose.amount_min, dose.amount_max, CONTRACT_UNITS[dose.unit.value], Span(0, 0)))
        routes.add(CONTRACT_ROUTES[dose.route.value])
        if dose.frequency:
            parsed = parse_frequency(dose.frequency)
            if parsed is None:
                raw_frequency = match_key(normalise(dose.frequency).text).strip()
            else:
                freqs.add(parsed)
    plain = blank(key, [*tokens.spans, *[m.span for m in mentions]])
    return _ClaimView(
        claim=claim,
        key=key,
        quantities=tuple(found),
        routes=frozenset(routes),
        frequencies=frozenset(freqs),
        raw_frequency=raw_frequency,
        species=frozenset(species),
        words=frozenset(content_words(plain)),
    )


def _verify(claim: Claim, passages: dict[str, PreparedPassage], config: VerifierConfig) -> ClaimVerdict:
    reasons: set[RejectReason] = set()
    cited = [passages[s] for s in claim.source_ids if s in passages]
    if len(cited) < len(claim.source_ids):
        reasons.add(RejectReason.UNKNOWN_CITATION)
    if any(p.has_instructions for p in cited):
        reasons.add(RejectReason.INSTRUCTION_IN_SOURCE)

    located: tuple[PreparedPassage, Span] | None = None
    for passage in cited:
        span = find_quote(passage, claim.quote)
        if span is not None:
            located = (passage, span)
            break
    if located is None:
        reasons.add(RejectReason.QUOTE_NOT_FOUND)
        return _verdict(claim, reasons, None, None, None)

    passage, quote = located
    view = _view(claim)
    reasons |= _fact_reasons(view, passage, quote)
    reasons |= _polarity_reasons(view, passage, quote)
    coverage = _coverage(view, passage, quote)
    needed = config.dose_min_coverage if view.has_dose else config.min_coverage
    if coverage < needed:
        reasons.add(RejectReason.ADDED_CONTENT)
    return _verdict(claim, reasons, passage, quote, coverage)


def _verdict(
    claim: Claim,
    reasons: set[RejectReason],
    passage: PreparedPassage | None,
    quote: Span | None,
    coverage: float | None,
) -> ClaimVerdict:
    start = end = None
    if passage is not None and quote is not None:
        start, end = passage.norm.original_span(quote.start, quote.end)
    return ClaimVerdict(
        claim_id=claim.claim_id,
        verified=not reasons,
        reasons=sorted(reasons),
        source_id=passage.passage.source_id if passage is not None else None,
        quote_start=start,
        quote_end=end,
        coverage=round(coverage, 4) if coverage is not None else None,
    )


# ---------------------------------------------------------------- layer 3: facts


def _contains_word(key: str, word: str) -> bool:
    return bool(word) and re.search(rf"(?<![\w]){re.escape(word)}(?![\w])", key) is not None


def _fact_reasons(view: _ClaimView, passage: PreparedPassage, quote: Span) -> set[RejectReason]:
    reasons: set[RejectReason] = set()
    in_quote = [q for q in passage.tokens.quantities if q.span.inside(quote.start, quote.end)]
    quote_key = passage.key[quote.start : quote.end]

    for q in view.quantities:
        if q.unit == "":
            if not any(o.values == q.values for o in in_quote):
                reasons.add(RejectReason.QUANTITY_NOT_IN_QUOTE)
            continue
        matches = [o for o in in_quote if o.values == q.values and o.unit == q.unit]
        if not matches:
            same_values = any(o.values == q.values for o in in_quote)
            reasons.add(RejectReason.UNIT_MISMATCH if same_values else RejectReason.QUANTITY_NOT_IN_QUOTE)
            continue
        if not q.dose_like:
            continue
        problems = [_dose_problems(view, passage, o, quote_key) for o in matches]
        if not any(not p for p in problems):
            reasons |= problems[0]

    if not view.has_dose:
        quote_routes = {r.route for r in passage.tokens.routes if r.span.inside(quote.start, quote.end)}
        if not view.routes <= quote_routes:
            reasons.add(RejectReason.ROUTE_NOT_IN_QUOTE)
        quote_freqs = {f.hours for f in passage.tokens.frequencies if f.span.inside(quote.start, quote.end)}
        if not view.frequencies <= quote_freqs:
            reasons.add(RejectReason.FREQUENCY_NOT_IN_QUOTE)
        if view.species and not view.species <= _quote_species(passage, quote):
            reasons.add(RejectReason.SPECIES_NOT_IN_SOURCE)
    elif not view.species:
        reasons.add(RejectReason.SPECIES_NOT_BOUND)

    dose = view.claim.dose
    if dose is not None:
        drug = match_key(normalise(dose.drug).text).strip()
        before = passage.key[: quote.start]
        if not (
            _contains_word(quote_key, drug)
            or _contains_word(before, drug)
            or _contains_word(passage.section_key, drug)
        ):
            reasons.add(RejectReason.DRUG_NOT_IN_SOURCE)
    return reasons


def _dose_problems(
    view: _ClaimView, passage: PreparedPassage, o: Quantity, quote_key: str
) -> set[RejectReason]:
    problems: set[RejectReason] = set()
    if view.species:
        scope = species_scope(passage, o)
        if not scope.usable:
            problems.add(RejectReason.SPECIES_NOT_BOUND)
        elif scope.values is not None and not view.species <= scope.values:
            problems.add(RejectReason.SPECIES_MISMATCH)
    if view.routes:
        bound = attributes(passage, o, "route")
        if not bound.usable or (bound.values is not None and not view.routes <= bound.values):
            problems.add(RejectReason.ROUTE_NOT_IN_QUOTE)
    if view.frequencies:
        bound = attributes(passage, o, "frequency")
        if not bound.usable or (bound.values is not None and not view.frequencies <= bound.values):
            problems.add(RejectReason.FREQUENCY_NOT_IN_QUOTE)
    if view.raw_frequency is not None and view.raw_frequency not in quote_key:
        problems.add(RejectReason.FREQUENCY_NOT_IN_QUOTE)
    return problems


def _quote_species(passage: PreparedPassage, quote: Span) -> frozenset[str]:
    """Species named in the clauses the quote lies in. A heading on another line never counts, and
    "animals" does not stand for a species the source does not name."""
    named: set[str] = set()
    for clause in passage.clauses:
        if clause.start < quote.end and quote.start < clause.end:
            for group in passage.groups:
                if group.span.inside(clause.start, clause.end):
                    named |= group.species
    return frozenset(named)


# ---------------------------------------------------------------- layer 4: polarity


def _alignment_words(key: str) -> set[str]:
    return content_words(key) | {m.species for m in species_mentions(key)}


def _polarity_reasons(view: _ClaimView, passage: PreparedPassage, quote: Span) -> set[RejectReason]:
    quote_parts: list[str] = []
    for clause in passage.clauses:
        start, end = max(clause.start, quote.start), min(clause.end, quote.end)
        if start < end:
            quote_parts.append(passage.key[start:end])
    whole = polarity(passage.key[quote.start : quote.end])
    claim_text = normalise(view.claim.text).text
    for clause in clauses(claim_text):
        part = view.key[clause.start : clause.end]
        words = _alignment_words(part)
        if not words:
            continue
        overlaps = [len(words & _alignment_words(q)) for q in quote_parts]
        best = max(overlaps, default=0)
        if best == 0:
            targets = {whole}
        else:
            targets = {polarity(q) for q, n in zip(quote_parts, overlaps, strict=True) if n == best}
        if targets != {polarity(part)}:
            return {RejectReason.NEGATION_MISMATCH}
    return set()


# ---------------------------------------------------------------- layer 5: added content


def _coverage(view: _ClaimView, passage: PreparedPassage, quote: Span) -> float:
    if not view.words:
        return 1.0
    source = content_words(passage.key[quote.start : quote.end]) | content_words(passage.section_key)
    return len(view.words & source) / len(view.words)
