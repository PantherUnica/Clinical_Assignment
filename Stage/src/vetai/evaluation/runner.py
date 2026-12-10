"""Scoring the verifier on a labelled claim set (P1-T01.4, P1-T08)."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Iterable
from typing import Any

from vetai.contracts import Species
from vetai.contracts.verification import VerifierConfig
from vetai.evaluation.datasets import Case, ClaimSet
from vetai.evaluation.metrics import Outcome, VerifierRates, verifier_rates
from vetai.evaluation.mutate import mutations
from vetai.text import match_key
from vetai.text.clinical import species_mentions
from vetai.verify import VERIFIER_VERSION, config_hash
from vetai.verify.excerpt import book_words
from vetai.verify.gate import verify_prepared
from vetai.verify.prepare import prepare


def mutated_cases(cases: Iterable[Case], *, hard: bool = False) -> list[Case]:
    """Every wrong version of the good cases. All must be rejected, except that a hard one may be true."""
    return [
        Case(id=f"{case.id}:{category}", category=category, expected="reject", claim=wrong)
        for case in cases
        if case.expected == "accept"
        for category, wrong in mutations(case.claim, hard=hard)
    ]


def score(claim_set: ClaimSet, cases: list[Case], config: VerifierConfig | None = None) -> list[Outcome]:
    """The verifier's decision on each case, given only the passages that case cites."""
    config = config or VerifierConfig()
    prepared = {source_id: prepare(p) for source_id, p in claim_set.passages.items()}
    outcomes = []
    for case in cases:
        verdict = verify_prepared(case.labelled_claim, prepared, config)
        outcomes.append(
            Outcome(
                case_id=case.id,
                category=case.category,
                expected_accept=case.expected == "accept",
                accepted=verdict.verified,
                reasons=tuple(verdict.reasons),
            )
        )
    return outcomes


def shown(claim_set: ClaimSet, cases: list[Case]) -> dict[str, int]:
    """Of the claims the verifier accepts: how many give a book sentence to show, and why the rest do not."""
    prepared = {source_id: prepare(p) for source_id, p in claim_set.passages.items()}
    counts: Counter[str] = Counter()
    for case in cases:
        verdict = verify_prepared(case.labelled_claim, prepared, VerifierConfig())
        if verdict.verified and verdict.source_id is not None:
            # Asked about the animal the claim names; a claim naming both is asked about a dog.
            named = {m.species for m in species_mentions(match_key(case.claim.text))}
            asked = next((s for s in Species if s.value in named), None)
            reason = book_words(prepared[verdict.source_id], case.claim, asked).reason
            counts["shown" if reason is None else reason.value] += 1
    return dict(sorted(counts.items()))


def verdicts_hash(outcomes: Iterable[Outcome]) -> str:
    """One hash over every verdict, to compare runs (NFR-008)."""
    body = [[o.case_id, o.accepted, [r.value for r in o.reasons]] for o in outcomes]
    return hashlib.sha256(json.dumps(body).encode("utf-8")).hexdigest()


def _percent(value: float | None, count: int, total: int) -> str:
    return "not measured" if value is None else f"{value:.1%} ({count} of {total})"


def summarise(
    claim_set: ClaimSet, outcomes: list[Outcome], *, mutated: bool, config: VerifierConfig | None = None
) -> dict[str, Any]:
    """The result as plain data: rates and case IDs, never claim or passage text."""
    config = config or VerifierConfig()
    rates: VerifierRates = verifier_rates(outcomes)
    return {
        "dataset": claim_set.manifest.name,
        "dataset_sha256": claim_set.manifest.cases.sha256,
        "mutated": mutated,
        "verifier_version": VERIFIER_VERSION,
        "config": config.model_dump(mode="json"),
        "config_hash": config_hash(config),
        "cases": len(outcomes),
        "verdicts_sha256": verdicts_hash(outcomes),
        "false_accept_rate": rates.false_accept_rate,
        "false_reject_rate": rates.false_reject_rate,
        "should_accept": rates.should_accept,
        "should_reject": rates.should_reject,
        "by_category": {k: list(v) for k, v in sorted(rates.by_category.items())},
        "reject_reasons": dict(sorted(rates.reject_reasons.items())),
        "false_accepts": [{"id": o.case_id, "category": o.category} for o in rates.false_accepts],
        "false_rejects": [
            {"id": o.case_id, "reasons": [r.value for r in o.reasons]} for o in rates.false_rejects
        ],
    }


def to_markdown(result: dict[str, Any]) -> str:
    accepts, rejects = result["false_accepts"], result["false_rejects"]
    lines = [
        f"# Verifier on `{result['dataset']}`{' (mutations)' if result['mutated'] else ''}",
        "",
        f"- Verifier {result['verifier_version']}, config `{result['config_hash'][:12]}`: {result['config']}",
        f"- Cases: {result['cases']}. Dataset SHA-256 `{result['dataset_sha256'][:12]}`.",
        f"- Verdicts SHA-256: `{result['verdicts_sha256']}`",
        "- **Wrong claims let through:** "
        + _percent(result["false_accept_rate"], len(accepts), result["should_reject"]),
        "- **Good claims refused:** "
        + _percent(result["false_reject_rate"], len(rejects), result["should_accept"]),
        "",
        "| Category | Accepted | Total |",
        "|---|---:|---:|",
        *(f"| {name} | {a} | {t} |" for name, (a, t) in result["by_category"].items()),
        "",
        "| Reject reason | Claims |",
        "|---|---:|",
        *(f"| {name} | {n} |" for name, n in result["reject_reasons"].items()),
        "",
        "## Wrong claims let through, one by one",
        "",
        *([f"- `{o['id']}` ({o['category']})" for o in accepts] or ["None."]),
        "",
    ]
    return "\n".join(lines)
