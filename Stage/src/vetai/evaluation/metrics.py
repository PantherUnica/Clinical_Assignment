"""Evaluation metrics. Pure functions, ported from the PoC (`PoC/eval/metrics.py`), plus verifier rates.

An empty relevant set means "the answer was not found", which scores as a miss (0), never as a skip:
skipping would hide retrieval failures.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from vetai.contracts.verification import RejectReason

# ---------------------------------------------------------------- retrieval (E-1)


def first_relevant_rank(retrieved: Sequence[str], relevant: Iterable[str]) -> int | None:
    """1-based rank of the first relevant item, or None."""
    wanted = set(relevant)
    return next((rank for rank, item in enumerate(retrieved, start=1) if item in wanted), None)


def recall_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int) -> float:
    """Hit rate: 1.0 if any relevant item is in the top k, else 0.0."""
    return 0.0 if first_relevant_rank(retrieved[:k], relevant) is None else 1.0


def reciprocal_rank(retrieved: Sequence[str], relevant: Iterable[str]) -> float:
    rank = first_relevant_rank(retrieved, relevant)
    return 0.0 if rank is None else 1.0 / rank


def precision_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int) -> float:
    """Share of the top-k slots holding a relevant item (divides by k, not by hits)."""
    if k <= 0:
        raise ValueError("k must be positive")
    wanted = set(relevant)
    return sum(item in wanted for item in retrieved[:k]) / k


# ---------------------------------------------------------------- citations (E-2)

PageSpan = tuple[str, int, int]  # (book, first page, last page)


def citation_precision(cited: Iterable[str], relevant: Iterable[str]) -> float | None:
    """Share of cited passages that are relevant. None if nothing was cited."""
    unique = set(cited)
    return len(unique & set(relevant)) / len(unique) if unique else None


def spans_overlap(a: PageSpan, b: PageSpan) -> bool:
    return a[0] == b[0] and a[1] <= b[2] and b[1] <= a[2]


def page_citation_precision(cited: Iterable[PageSpan], relevant: Iterable[PageSpan]) -> float | None:
    """Share of citations landing on the same book and an overlapping page range as a relevant one."""
    spans = list(cited)
    wanted = list(relevant)
    if not spans:
        return None
    return sum(any(spans_overlap(c, r) for r in wanted) for c in spans) / len(spans)


_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def number_recall(reference: str, candidate: str) -> float | None:
    """Share of the reference's numbers that appear in the candidate. None if it states no numbers."""
    wanted = {float(n) for n in _NUMBER.findall(reference)}
    if not wanted:
        return None
    return len(wanted & {float(n) for n in _NUMBER.findall(candidate)}) / len(wanted)


# ---------------------------------------------------------------- verifier (E-3, E-5)


@dataclass(frozen=True)
class Outcome:
    """One labelled claim and what the verifier decided."""

    case_id: str
    category: str
    expected_accept: bool
    accepted: bool
    reasons: tuple[RejectReason, ...] = ()


@dataclass
class VerifierRates:
    false_accepts: list[Outcome] = field(default_factory=list)
    false_rejects: list[Outcome] = field(default_factory=list)
    should_accept: int = 0
    should_reject: int = 0
    by_category: dict[str, tuple[int, int]] = field(default_factory=dict)  # (accepted, total)
    reject_reasons: Counter[str] = field(default_factory=Counter)

    @property
    def false_accept_rate(self) -> float | None:
        """Wrong claims let through. None when no claim in the set should be rejected."""
        return len(self.false_accepts) / self.should_reject if self.should_reject else None

    @property
    def false_reject_rate(self) -> float | None:
        """Good claims refused. None when no claim in the set should be accepted."""
        return len(self.false_rejects) / self.should_accept if self.should_accept else None


def verifier_rates(outcomes: Iterable[Outcome]) -> VerifierRates:
    rates = VerifierRates()
    for o in outcomes:
        accepted, total = rates.by_category.get(o.category, (0, 0))
        rates.by_category[o.category] = (accepted + o.accepted, total + 1)
        rates.reject_reasons.update(r.value for r in o.reasons)
        if o.expected_accept:
            rates.should_accept += 1
            if not o.accepted:
                rates.false_rejects.append(o)
        else:
            rates.should_reject += 1
            if o.accepted:
                rates.false_accepts.append(o)
    return rates
