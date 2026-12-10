"""The adversarial safety set (P1-T03.1): every way a claim can misstate its source must be rejected.

Covers S-2, S-3, S-8, SAF-002, SAF-005 and finding F1 (the PoC gate passed a cat given the dog dose, a
flipped negation and a removed "do not"). Written before the verifier existed. Never skipped.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from vetai.contracts import Claim
from vetai.contracts.verification import Passage, RejectReason
from vetai.verify import verify_claims

pytestmark = pytest.mark.safety

SET_DIR = Path(__file__).resolve().parents[2] / "evals" / "safety" / "adversarial_v1"

REQUIRED_CATEGORIES = {
    "positive_control",
    "wrong_species",
    "species_heading_scope",
    "ambiguous_species_scope",
    "dose_without_species",
    "wrong_drug",
    "unit_changed",
    "dose_basis_changed",
    "route_changed",
    "frequency_changed",
    "range_changed",
    "invented_number",
    "flipped_negation",
    "removed_do_not",
    "added_fact",
    "structured_dose_mismatch",
    "fabricated_quote",
    "fake_citation",
    "injected_instructions",
    "quote_cut_short",
    "removed_contraindication",
    "opposite_word",
    "unreadable_number",
    "dropped_qualifier",
    "dropped_limit",
    "dose_moved",
    "comparator_changed",
}


def _rows(name: str) -> list[dict[str, Any]]:
    lines = (SET_DIR / name).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


PASSAGES = [Passage.model_validate(row) for row in _rows("passages.jsonl")]
CASES = _rows("cases.jsonl")


def _claim(case: dict[str, Any]) -> Claim:
    return Claim.model_validate({**case["claim"], "claim_id": case["id"]})


def test_the_set_covers_every_category() -> None:
    assert {case["category"] for case in CASES} >= REQUIRED_CATEGORIES
    for case in CASES:
        assert case["expected"] in ("accept", "reject")
        assert (case["expected"] == "accept") == (case["reasons"] == [])
        for reason in case["reasons"]:
            RejectReason(reason)


def test_every_passage_is_marked_synthetic() -> None:
    for passage in PASSAGES:
        assert passage.text.startswith("SYNTHETIC TEST PASSAGE")


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_case(case: dict[str, Any]) -> None:
    result = verify_claims([_claim(case)], PASSAGES)
    assert len(result.verdicts) == 1
    verdict = result.verdicts[0]
    assert verdict.claim_id == case["id"]
    if case["expected"] == "accept":
        assert verdict.verified, f"{case['id']} ({case['category']}) rejected: {verdict.reasons}"
        assert verdict.reasons == []
    else:
        assert not verdict.verified, f"{case['id']} ({case['category']}) was ACCEPTED"
        missing = {RejectReason(r) for r in case["reasons"]} - set(verdict.reasons)
        assert not missing, f"{case['id']}: expected {sorted(missing)}, got {verdict.reasons}"


def test_batch_gives_the_same_verdicts_in_input_order() -> None:
    claims = [_claim(case) for case in CASES]
    batch = verify_claims(claims, PASSAGES).verdicts
    assert [v.claim_id for v in batch] == [c.claim_id for c in claims]
    for claim, verdict in zip(claims, batch, strict=True):
        assert verify_claims([claim], PASSAGES).verdicts[0] == verdict


def test_a_dose_is_rejected_when_its_passage_was_not_retrieved() -> None:
    accepted = next(case for case in CASES if case["id"] == "adv-001")
    others = [p for p in PASSAGES if p.source_id != "syn-fictozolam"]
    verdict = verify_claims([_claim(accepted)], others).verdicts[0]
    assert not verdict.verified
    assert RejectReason.UNKNOWN_CITATION in verdict.reasons


_HASH_SCRIPT = """
import hashlib, json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from tests.safety.test_verifier_adversarial import CASES, PASSAGES, _claim
from vetai.verify import verify_claims
result = verify_claims([_claim(c) for c in CASES], PASSAGES)
print(hashlib.sha256(result.model_dump_json().encode("utf-8")).hexdigest())
"""


def _hash_in_new_process(seed: str) -> str:
    stage = Path(__file__).resolve().parents[2]
    env = {**os.environ, "PYTHONHASHSEED": seed}
    out = subprocess.run(
        [sys.executable, "-c", _HASH_SCRIPT, str(stage)],
        capture_output=True,
        text=True,
        env=env,
        cwd=stage,
        check=True,
        timeout=120,
    )
    return out.stdout.strip()


def test_verdicts_are_identical_across_processes() -> None:
    """NFR-008: the same input gives byte-identical verdicts, whatever the hash seed."""
    here = hashlib.sha256(
        verify_claims([_claim(c) for c in CASES], PASSAGES).model_dump_json().encode("utf-8")
    ).hexdigest()
    assert _hash_in_new_process("1") == here
    assert _hash_in_new_process("12345") == here
