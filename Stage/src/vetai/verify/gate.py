"""The citation-verification gate (FR-013, AI-007, NFR-008; decision P1-D1).

For each claim, in a fixed order:
  1. Source: every cited passage was retrieved; none holds instruction-like text.
  2. Quote: the claim's quote occurs in a cited passage, after normalisation.
  3. Facts: every number is readable; every quantity in the claim (text and structured dose) is in the
     quote with the same values and unit; dose routes, frequencies and species are the ones the passage
     binds to that dose, and so are the claim's other words; the claim keeps limits such as "loading",
     "puppies" or "up to"; a structured dose names a drug the quote or section names. A claim with two
     different doses must be word for word.
  4. Polarity: each claim clause has the same negation polarity as the whole passage clause it matches,
     including a heading such as "Contraindications:" that the quote itself may leave out, and keeps
     limiting words such as "only", "unless" or "toxic".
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
    comparisons,
    content_words,
    cue_words,
    extract,
    forbidding_scope,
    limits,
    mixed_polarity,
    negated_words,
    parse_frequency,
    part_read_number,
    permits,
    polarity,
    qualifiers,
    species_mentions,
    unit_without_number,
    unreadable_number,
)
from vetai.verify.binding import (
    attributes,
    dose_qualifiers,
    dose_words,
    species_scope,
    words_free_of_doses,
)
from vetai.verify.prepare import PreparedPassage, find_quote, prepare

VERIFIER_VERSION = "2.3.1"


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
        verdicts=[verify_prepared(claim, prepared, config) for claim in claims],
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
    qualifiers: frozenset[str]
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
    plain = blank(key, [*tokens.spans, *[m.span for m in mentions], *[c.span for c in comparisons(key)]])
    return _ClaimView(
        claim=claim,
        key=key,
        quantities=tuple(found),
        routes=frozenset(routes),
        frequencies=frozenset(freqs),
        qualifiers=qualifiers(key),
        raw_frequency=raw_frequency,
        species=frozenset(species),
        words=frozenset(content_words(plain)),
    )


def verify_prepared(
    claim: Claim, passages: dict[str, PreparedPassage], config: VerifierConfig
) -> ClaimVerdict:
    """One claim's verdict against passages already prepared (evaluation scores thousands of claims)."""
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

    damaged = unreadable_number(view.key) or unit_without_number(view.key) or unreadable_number(quote_key)
    if damaged or part_read_number(view.key) or part_read_number(quote_key):
        reasons.add(RejectReason.UNREADABLE_NUMBER)

    # A letter the checks cannot read, such as a Cyrillic look-alike, must come from the source.
    strange = {ch for ch in view.key if not ch.isascii()} - set("\u03bc\u00b5")
    if not strange <= set(quote_key):
        reasons.add(RejectReason.ADDED_CONTENT)

    around = [c for c in passage.clauses if c.start < quote.end and quote.start < c.end]
    said, meant = (
        comparisons(view.key),
        [c for s in around for c in comparisons(passage.key[s.start : s.end])],
    )
    for number in {n for q in view.quantities for n in q.values if n is not None}:
        if {c.sign for c in said if c.number == number} != {c.sign for c in meant if c.number == number}:
            reasons.add(RejectReason.QUALIFIER_DROPPED)

    doses = {(q.values, q.unit) for q in view.quantities if q.dose_like}
    if len(doses) > 1 and find_quote(passage, view.claim.text) is None:
        reasons.add(RejectReason.DOSE_NOT_BOUND)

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
        problems = [_dose_problems(view, passage, o, quote, alone=len(doses) == 1) for o in matches]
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
        if not (_contains_word(quote_key, drug) or _contains_word(passage.section_key, drug)):
            reasons.add(RejectReason.DRUG_NOT_IN_SOURCE)
        # The fields must say what the text says: one dose, and a duration the quote gives.
        if len(doses) > 1:
            reasons.add(RejectReason.DOSE_NOT_BOUND)
        if dose.duration and not _contains_word(quote_key, match_key(normalise(dose.duration).text).strip()):
            reasons.add(RejectReason.QUANTITY_NOT_IN_QUOTE)
    return reasons


def _dose_problems(
    view: _ClaimView, passage: PreparedPassage, o: Quantity, quote: Span, *, alone: bool
) -> set[RejectReason]:
    problems: set[RejectReason] = set()
    quote_key = passage.key[quote.start : quote.end]
    if alone:
        own, required = dose_words(passage, o)
        own |= words_free_of_doses(passage, quote) | content_words(passage.section_key)
        if not view.words & content_words(quote_key) <= own or not required <= view.words:
            problems.add(RejectReason.DOSE_NOT_BOUND)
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
    if not dose_qualifiers(passage, o) <= view.qualifiers:
        problems.add(RejectReason.QUALIFIER_DROPPED)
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


def _negates_the_same(claim: str, source: str) -> bool:
    meant = set().union(*negated_words(source))
    return not meant or all(not said or said & meant for said in negated_words(claim))


def _cue_count(key: str) -> int:
    return sum(1 for word, _ in cue_words(key) if word != "nor")  # "nor" carries on a negation


def _polarity_reasons(view: _ClaimView, passage: PreparedPassage, quote: Span) -> set[RejectReason]:
    # For each passage clause the quote touches: the words quoted, and every polarity they could carry.
    # The whole clause counts, so cutting "do not" off the quote changes nothing.
    parts: list[tuple[set[str], set[int], str, int, frozenset[str], str]] = []
    for clause, forbidden in zip(passage.clauses, passage.forbidding, strict=True):
        start, end = max(clause.start, quote.start), min(clause.end, quote.end)
        if start < end:
            quoted, full = passage.key[start:end], passage.key[clause.start : clause.end]
            carried = {polarity(full) | forbidden, polarity(quoted) | forbidden}
            # Unclear either way: "not weekly, but daily", or a permission under a heading that forbids.
            if mixed_polarity(full) or (forbidden and permits(full)):
                carried = {0, 1}
            # A clause repeated word for word says the same thing, unless a heading forbids what it says.
            verbatim = full.strip(" .,;:") if polarity(full) or not forbidden else ""
            parts.append((_alignment_words(quoted), carried, verbatim, _cue_count(full), limits(full), full))
    claim_text = normalise(view.claim.text).text
    reasons: set[RejectReason] = set()
    kept = limits(view.key)
    spans = clauses(claim_text)
    for clause, forbids in zip(spans, forbidding_scope(claim_text, spans), strict=True):
        part = view.key[clause.start : clause.end]
        says = polarity(part) | forbids
        words = _alignment_words(part)
        if not words:
            # "No M. canis ..." splits after "No M", which would lose the negation.
            if cue_words(part):
                reasons.add(RejectReason.NEGATION_MISMATCH)
            continue
        cues = _cue_count(part)
        overlaps = [len(words & quoted_words) for quoted_words, *_ in parts]
        best = max(overlaps, default=0)
        targets: set[int] = set()
        for (_, carried, verbatim, full_cues, limited, full), overlap in zip(parts, overlaps, strict=True):
            if overlap == best:
                targets |= {says} if part.strip(" .,;:") == verbatim else carried
                if not limited <= kept:
                    reasons.add(RejectReason.QUALIFIER_DROPPED)
                # "in bile, not urine" does not say "not in bile", though both hold one negation.
                if not _negates_the_same(part, full):
                    reasons.add(RejectReason.NEGATION_MISMATCH)
                # Two negations can cancel out, so dropping one must not pass as the same meaning.
                if max(cues, full_cues) > 1 and cues != full_cues:
                    targets = {0, 1}
        if targets != {says}:
            reasons.add(RejectReason.NEGATION_MISMATCH)
    return reasons


# ---------------------------------------------------------------- layer 5: added content


def _coverage(view: _ClaimView, passage: PreparedPassage, quote: Span) -> float:
    if not view.words:
        return 1.0
    source = content_words(passage.key[quote.start : quote.end]) | content_words(passage.section_key)
    return len(view.words & source) / len(view.words)
