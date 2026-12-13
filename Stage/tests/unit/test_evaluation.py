"""The evaluation tools: metrics, datasets, splits, mutations, runner (P1-T01 to T03)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any, Literal

import pytest
from scripts import eval_verifier

from vetai.config import STAGE_DIR
from vetai.contracts import Claim, Species
from vetai.contracts.verification import Passage, RejectReason
from vetai.evaluation import metrics as m
from vetai.evaluation.claim_sets import (
    build_claim,
    claim_species,
    connected_groups,
    is_held_out,
    pick_quote,
)
from vetai.evaluation.datasets import (
    MANIFEST_DIR,
    SEEN_QUESTIONS,
    DatasetError,
    HeldOutError,
    Manifest,
    check_files,
    describe_file,
    load_claim_set,
    load_manifest,
    question_hash,
    seen_overlap,
)
from vetai.evaluation.mutate import HARD_MUTATIONS, MUTATIONS, mutations
from vetai.evaluation.runner import mutated_cases, score, shown, summarise, to_markdown, verdicts_hash
from vetai.verify import verify_claims

pytestmark = pytest.mark.unit

# ---------------------------------------------------------------- metrics, ported from the PoC's tests

RANKED = list("abcdefghij")


def test_first_relevant_rank() -> None:
    assert m.first_relevant_rank(RANKED, {"c", "h"}) == 3
    assert m.first_relevant_rank(RANKED, {"z"}) is None
    assert m.first_relevant_rank(RANKED, set()) is None


def test_recall_at_k_is_hit_rate() -> None:
    assert m.recall_at_k(RANKED, {"c"}, 3) == 1.0
    assert m.recall_at_k(RANKED, {"c"}, 2) == 0.0


def test_an_empty_relevant_set_is_a_miss_not_a_skip() -> None:
    assert m.recall_at_k(RANKED, set(), 10) == 0.0
    assert m.reciprocal_rank(RANKED, set()) == 0.0
    assert m.precision_at_k(RANKED, set(), 5) == 0.0


def test_reciprocal_rank_and_precision() -> None:
    assert m.reciprocal_rank(RANKED, {"d", "b"}) == pytest.approx(0.5)
    assert m.precision_at_k(RANKED, {"a", "c", "z"}, 5) == pytest.approx(2 / 5)
    assert m.precision_at_k(["a"], {"a"}, 5) == pytest.approx(1 / 5)
    with pytest.raises(ValueError, match="positive"):
        m.precision_at_k(RANKED, {"a"}, 0)


def test_citation_metrics() -> None:
    assert m.citation_precision(["a", "b"], {"a"}) == pytest.approx(0.5)
    assert m.citation_precision(["a", "a"], {"a"}) == 1.0
    assert m.citation_precision([], {"a"}) is None
    assert m.spans_overlap(("B", 10, 12), ("B", 12, 14))
    assert not m.spans_overlap(("B", 10, 11), ("B", 12, 14))
    assert not m.spans_overlap(("A", 10, 12), ("B", 10, 12))
    relevant = [("B", 10, 11)]
    assert m.page_citation_precision([("B", 11, 12), ("B", 40, 41)], relevant) == pytest.approx(0.5)
    assert m.page_citation_precision([], relevant) is None


def test_number_recall() -> None:
    reference = "0.625-1.25 mg per cat p.o. q24h"
    assert m.number_recall(reference, "Give 0.625 mg, up to 1.25 mg q24h") == 1.0
    assert m.number_recall(reference, "Give 0.625 mg once daily") == pytest.approx(1 / 3)
    assert m.number_recall("No numbers here", "anything") is None


def test_verifier_rates_by_hand() -> None:
    added = (RejectReason.ADDED_CONTENT,)
    rates = m.verifier_rates(
        [
            m.Outcome("good-1", "good", True, True),
            m.Outcome("good-2", "good", True, False, added),
            m.Outcome("good-3", "good", True, True),
            m.Outcome("bad-1", "swap", False, True),
            m.Outcome("bad-2", "swap", False, False, added),
        ]
    )
    assert rates.false_reject_rate == pytest.approx(1 / 3)
    assert rates.false_accept_rate == pytest.approx(1 / 2)
    assert [o.case_id for o in rates.false_accepts] == ["bad-1"]
    assert rates.by_category == {"good": (2, 3), "swap": (1, 2)}
    assert rates.reject_reasons == {"added_content": 2}


def test_verifier_rates_with_nothing_to_measure_are_none() -> None:
    rates = m.verifier_rates([])
    assert rates.false_accept_rate is None and rates.false_reject_rate is None


# ---------------------------------------------------------------- datasets

TEXT = "SYNTHETIC. Fictozolam is given to dogs at 2 mg/kg PO every 12 hours."
QUOTE = "Fictozolam is given to dogs at 2 mg/kg PO every 12 hours"


def row(case_id: str, expected: str, text: str) -> dict[str, Any]:
    claim = {"claim_id": case_id, "text": text, "quote": QUOTE, "source_ids": ["syn"]}
    return {"id": case_id, "category": "synthetic", "expected": expected, "claim": claim}


def dataset(
    root: Path, rows: list[dict[str, Any]], split: Literal["dev", "held_out", "safety"] = "dev"
) -> Manifest:
    cases, passages = root / "cases.jsonl", root / "passages.jsonl"
    cases.write_bytes("".join(json.dumps(r) + "\n" for r in rows).encode())
    passages.write_bytes((json.dumps({"source_id": "syn", "text": TEXT}) + "\n").encode())
    return Manifest(
        name="synthetic",
        version=1,
        split=split,
        location="local",
        cases=describe_file(cases, root),
        passages=describe_file(passages, root),
        origin="test",
        licence="own work",
        created=date(2026, 12, 10),
    )


GOOD_ROW = row("good", "accept", "Fictozolam is given to dogs at 2 mg/kg PO every 12 hours.")


def test_a_dataset_loads_when_its_files_match(tmp_path: Path) -> None:
    claims = load_claim_set(dataset(tmp_path, [GOOD_ROW]), root=tmp_path)
    assert [c.id for c in claims.cases] == ["good"] and set(claims.passages) == {"syn"}


@pytest.mark.parametrize("name", ["cases.jsonl", "passages.jsonl"])
def test_one_changed_byte_fails(tmp_path: Path, name: str) -> None:
    manifest = dataset(tmp_path, [GOOD_ROW])
    path = tmp_path / name
    path.write_bytes(path.read_bytes().replace(b"dogs", b"cogs", 1))
    with pytest.raises(DatasetError, match="not the file the manifest describes"):
        load_claim_set(manifest, root=tmp_path)


def test_a_missing_file_fails(tmp_path: Path) -> None:
    manifest = dataset(tmp_path, [GOOD_ROW])
    (tmp_path / "passages.jsonl").unlink()
    with pytest.raises(DatasetError, match="missing"):
        load_claim_set(manifest, root=tmp_path)


def test_an_unknown_dataset_fails() -> None:
    with pytest.raises(DatasetError, match="no manifest"):
        load_manifest("does_not_exist")


def test_the_held_out_split_needs_the_gate(tmp_path: Path) -> None:
    manifest = dataset(tmp_path, [GOOD_ROW], split="held_out")
    with pytest.raises(HeldOutError):
        load_claim_set(manifest, root=tmp_path)
    assert load_claim_set(manifest, gate=True, root=tmp_path).cases


@pytest.mark.parametrize("path", sorted(MANIFEST_DIR.glob("*_v*.json")), ids=lambda p: p.stem)
def test_every_committed_manifest_matches_its_files(path: Path) -> None:
    """For the held-out set this reads the file's hash only, never its claims."""
    manifest = load_manifest(path.stem)
    assert manifest.name == path.stem
    if manifest.location == "local" and not (manifest.root / manifest.cases.path).is_file():
        pytest.skip(f"{manifest.name} is made from books and is not on this machine")
    assert check_files(manifest) == []


# ---------------------------------------------------------------- splits and leakage


def test_the_split_is_the_same_every_time_and_about_the_right_size() -> None:
    groups = [f"book | chapter {n}" for n in range(1000)]
    first = [is_held_out(g, "seed") for g in groups]
    assert first == [is_held_out(g, "seed") for g in groups]
    assert first != [is_held_out(g, "another seed") for g in groups]
    assert 0.25 < sum(first) / len(first) < 0.35


def test_claims_that_share_a_chapter_are_in_one_group() -> None:
    groups = connected_groups({"a": ["ch1"], "b": ["ch1", "ch2"], "c": ["ch2"], "d": ["ch9"]})
    assert groups["a"] == groups["b"] == groups["c"] != groups["d"]


def test_no_held_out_group_is_in_the_real_dev_split() -> None:
    """The split is decided by the group name, so the held-out file need not be opened."""
    manifest = load_manifest("poc_claims_dev_v1")
    path = manifest.root / manifest.cases.path
    if not path.is_file():
        pytest.skip("the PoC claim sets are made from books and are not on this machine")
    groups = {json.loads(line)["group"] for line in path.read_text(encoding="utf-8").splitlines()}
    assert groups and not any(is_held_out(group, "vetai-p1-claims-v1") for group in groups)


def test_pick_quote_is_verbatim_and_holds_the_claim() -> None:
    text = "Unrelated first. Fictozolam is given to dogs at 2 mg/kg PO. Unrelated last."
    quote, share = pick_quote("Dogs are given fictozolam 2 mg/kg orally.", text)
    assert quote in text and "2 mg/kg" in quote and "Unrelated" not in quote
    assert share > 0.8  # "orally" and "PO" match as a route, not as a word


def test_claim_species_is_never_guessed() -> None:
    assert claim_species("Give to dogs") == Species.DOG
    assert claim_species("Give to dogs and cats") is None
    assert claim_species("Give to ferrets") is None
    assert build_claim("c", "Give to cats", "q", "s").species == Species.CAT


def test_planted_leakage_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "seen.json"
    path.write_text(json.dumps({"questions": {"q1": question_hash("What is the dose?"), "q2": None}}))
    assert seen_overlap(question_ids=["q2", "fresh"], path=path) == ["q2"]
    assert seen_overlap(questions=["what is  THE dose"], path=path) == ["q1"]
    assert seen_overlap(question_ids=["fresh"], questions=["Something else?"], path=path) == []


def test_every_poc_question_is_listed_as_seen() -> None:
    seen = json.loads(SEEN_QUESTIONS.read_text(encoding="utf-8"))["questions"]
    assert len(seen) == 240 and all(seen.values())
    assert seen_overlap(question_ids=["bsava-001"]) == ["bsava-001"]


# ---------------------------------------------------------------- mutations


def make(text: str, quote: str | None = None) -> Claim:
    return Claim(claim_id="c", text=text, quote=quote or text, source_ids=["s"])


MUTANTS = {
    "species_swapped": ("Safe in dogs.", "Safe in cats."),
    "number_changed": ("Give 2 mg/kg to dogs.", "Give 20 mg/kg to dogs."),
    "unit_changed": ("Give 2 mg/kg to dogs.", "Give 2 mcg/kg to dogs."),
    "basis_changed": ("Give 2 mg/kg to dogs.", "Give 2 mg per animal to dogs."),
    "route_changed": ("Give orally to dogs.", "Give IV to dogs."),
    "frequency_changed": ("Give every 12 hours.", "Give q24h."),
    "negation_removed": ("Do not give to dogs.", "Do give to dogs."),
    "negation_added": ("It is given to dogs.", "It is not given to dogs."),
    "opposite_word": ("It increases appetite.", "It decreases appetite."),
}


HARD_QUOTE = "Dogs: 2 mg/kg PO every 12 hours. Cats: 1 mg/kg SC every 24 hours."
HARD_MUTANTS = {
    "species_from_quote": "cats: 2 mg/kg PO q12h.",
    "number_from_quote": "Dogs: 1 mg/kg PO q12h.",
    "route_from_quote": "Dogs: 2 mg/kg SC q12h.",
    "frequency_from_quote": "Dogs: 2 mg/kg PO every 24 hours.",
}


def test_every_mutation_has_a_case() -> None:
    assert set(MUTANTS) == set(MUTATIONS)
    assert set(HARD_MUTANTS) == set(HARD_MUTATIONS)


def test_hard_mutations_mix_up_parts_of_the_quote_and_the_verifier_refuses_them() -> None:
    claim = make("Dogs: 2 mg/kg PO q12h.", HARD_QUOTE)
    assert {k: c.text for k, c in mutations(claim, hard=True)} == HARD_MUTANTS
    for _, wrong in mutations(claim, hard=True):
        passage = Passage(source_id="s", text=HARD_QUOTE)
        assert not verify_claims([wrong], [passage]).verdicts[0].verified
    assert mutations(make("Dogs: 2 mg/kg PO q12h."), hard=True) == []


def test_shown_counts_the_book_sentences(tmp_path: Path) -> None:
    claims = load_claim_set(dataset(tmp_path, [GOOD_ROW]), root=tmp_path)
    assert shown(claims, claims.cases) == {"drug_not_in_source": 1}  # the passage has no section, so no drug


@pytest.mark.parametrize("category", sorted(MUTANTS))
def test_mutation(category: str) -> None:
    text, wrong = MUTANTS[category]
    assert dict(mutations(make(text)))[category].text == wrong


@pytest.mark.parametrize("text", [text for text, _ in MUTANTS.values()] + ["Nothing to change here"])
def test_a_mutation_always_changes_the_claim_and_keeps_the_quote(text: str) -> None:
    claim = make(text)
    for _, wrong in mutations(claim):
        assert wrong.text != claim.text and wrong.quote == claim.quote


def test_a_mutation_that_might_be_true_is_not_made() -> None:
    both = make(
        "Give to dogs orally every 12 hours.", "Dogs, cats: orally or IV, IM, SC, q12h, q24h, q8h, q6h"
    )
    made = dict(mutations(both))
    assert not {"species_swapped", "route_changed", "frequency_changed"} & set(made)
    assert mutations(make("Nothing to change here")) == []


# ---------------------------------------------------------------- runner


def test_the_runner_lists_a_planted_false_accept_and_holds_no_text(tmp_path: Path) -> None:
    planted = row("planted", "reject", GOOD_ROW["claim"]["text"])  # true, but labelled wrong
    claims = load_claim_set(dataset(tmp_path, [GOOD_ROW, planted]), root=tmp_path)
    result = summarise(claims, score(claims, claims.cases), mutated=False)
    assert result["false_accepts"] == [{"id": "planted", "category": "synthetic"}]
    assert result["false_accept_rate"] == 1.0 and result["false_reject_rate"] == 0.0
    report = to_markdown(result)
    assert "`planted`" in report
    assert "Fictozolam" not in report and "Fictozolam" not in json.dumps(result)


def test_mutations_of_a_good_claim_are_all_rejected(tmp_path: Path) -> None:
    claims = load_claim_set(dataset(tmp_path, [GOOD_ROW]), root=tmp_path)
    wrong = mutated_cases(claims.cases)
    assert len(wrong) >= 6 and all(c.expected == "reject" for c in wrong)
    assert not any(o.accepted for o in score(claims, wrong))


def test_the_verdict_hash_sees_one_changed_verdict(tmp_path: Path) -> None:
    claims = load_claim_set(dataset(tmp_path, [GOOD_ROW]), root=tmp_path)
    good = score(claims, claims.cases)
    assert verdicts_hash(good) == verdicts_hash(score(claims, claims.cases))
    assert verdicts_hash(good) != verdicts_hash(score(claims, mutated_cases(claims.cases)[:1]))


def test_the_command_scores_the_safety_set(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert eval_verifier.main(["adversarial_v1", "--out", str(tmp_path)]) == 0
    result = json.loads((tmp_path / "verifier_adversarial_v1.json").read_text(encoding="utf-8"))
    assert result["false_accepts"] == [] and result["false_rejects"] == []
    assert "Wrong claims let through:** 0.0%" in capsys.readouterr().out


def test_the_command_refuses_the_held_out_set(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert eval_verifier.main(["poc_claims_held_out_v1", "--out", str(tmp_path)]) == 2
    assert "REFUSED" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_verdicts_match_in_separate_processes(tmp_path: Path) -> None:
    script = str(STAGE_DIR / "scripts" / "eval_verifier.py")
    hashes = set()
    for seed in ("1", "12345"):
        out = tmp_path / seed
        subprocess.run(
            [sys.executable, script, "adversarial_v1", "--out", str(out)],
            check=True,
            capture_output=True,
            env={**os.environ, "PYTHONHASHSEED": seed},
        )
        hashes.add(json.loads((out / "verifier_adversarial_v1.json").read_text())["verdicts_sha256"])
    assert len(hashes) == 1


def test_the_phase_3_test_questions_need_the_gate_and_must_not_change(tmp_path: Path) -> None:
    from vetai.evaluation import questions

    with pytest.raises(HeldOutError):
        questions.load_p3_test_questions()
    changed = tmp_path / "questions.jsonl"
    changed.write_text('{"id": "g3-01"}\n', encoding="utf-8")
    with pytest.raises(DatasetError):
        questions.load_p3_test_questions(gate=True, path=changed)
