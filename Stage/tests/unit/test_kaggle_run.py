"""Bake-off scoring: verified claims and bad replies are counted by the laptop's own verifier (P3-T02.2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from scripts import kaggle_run


def test_replies_are_scored_by_the_verifier_here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    passage = {
        "passage_id": "a:1",
        "book_id": "a",
        "section": None,
        "body": "Fictitis is treated with rest.",
        "page_start": 1,
        "page_end": 1,
    }
    rows = [
        {"id": f"q{n}", "question": "Fictitis?", "required_books": ["a"], "passages": [passage]}
        for n in (1, 2, 3, 4)
    ]
    frozen = tmp_path / "passages.jsonl"
    frozen.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    monkeypatch.setattr(kaggle_run, "FROZEN", frozen)

    def reply(claims: list[dict[str, object]], answerable: bool = True) -> str:
        return json.dumps({"answerable": answerable, "claims": claims, "conflict": None})

    good = {"text": "Fictitis is treated with rest.", "quote": "Fictitis is treated with rest.", "passage": 1}
    wrong = {"text": "Fictitis is treated with surgery.", "quote": "treated with surgery", "passage": 1}
    answers = [
        {"id": "q1", "raw": reply([good]), "seconds": 2.0},
        {"id": "q2", "raw": reply([wrong]), "seconds": 4.0},
        {"id": "q3", "raw": "Sure! " + reply([good]), "seconds": 3.0},
        {"id": "q4", "raw": reply([], answerable=False), "seconds": 1.0},
    ]
    result = kaggle_run.score(answers)
    assert (result["answered_from_a_required_book"], result["claims"], result["claims_verified"]) == (1, 2, 1)
    assert (result["malformed_replies"], result["said_no_answer"], result["mean_seconds"]) == (1, 1, 2.5)


def test_the_species_is_the_one_animal_the_question_names() -> None:
    from vetai.contracts import Species

    assert kaggle_run.asked_species("What dose of fictimab for a cat?") is Species.CAT
    assert kaggle_run.asked_species("Fictitis in dogs and cats?") is None  # two animals: none is assumed
    assert kaggle_run.asked_species("What is fictitis?") is None


def test_a_dose_for_another_animal_is_rejected_when_the_question_names_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    passage = {
        "passage_id": "a:1",
        "book_id": "a",
        "section": None,
        "page_start": 1,
        "page_end": 1,
        "body": "Dogs: fictimab 5 mg/kg orally once daily.",
    }
    row = {"id": "q1", "question": "Fictimab dose for a cat?", "required_books": ["a"], "passages": [passage]}
    frozen = tmp_path / "passages.jsonl"
    frozen.write_text(json.dumps(row), encoding="utf-8")
    monkeypatch.setattr(kaggle_run, "FROZEN", frozen)
    quote = "Dogs: fictimab 5 mg/kg orally once daily."
    raw = json.dumps(
        {"answerable": True, "claims": [{"text": quote, "quote": quote, "passage": 1}], "conflict": None}
    )
    assert kaggle_run.score([{"id": "q1", "raw": raw, "seconds": 1.0}])["claims_verified"] == 0
