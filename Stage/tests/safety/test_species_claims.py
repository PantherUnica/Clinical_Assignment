"""Claims that do not name the animal (P3-D12 C, verifier 2.4.0).

A claim without a dose is shown for a dog or a cat only if its passage names that animal, in its heading or
its text, and the claim names no other animal. Doses keep the old rule: the animal is named where the dose is.
"""

from __future__ import annotations

import json

import pytest

from vetai import chat
from vetai.audit import MemoryAuditSink
from vetai.bundle import BUNDLE
from vetai.contracts import QueryRequest, Species
from vetai.contracts.verification import Passage
from vetai.generation import read_reply
from vetai.pipeline import answer_query
from vetai.retrieval.fulltext import Found

pytestmark = pytest.mark.safety

SIGNS = "Signs include lethargy and weakness."


def ask(body: str, quote: str, species: Species | None = Species.DOG, section: str = "Fictitis") -> str:
    """The kind of answer the vet gets, and the whole answer, as one string to search."""
    found = Found("book-a:000001", "book-a", section, body, 12, 13, True, 1.0)
    raw = json.dumps(
        {"answerable": True, "claims": [{"text": quote, "quote": quote, "passage": 1}], "conflict": None}
    )
    source = chat.draft_source(lambda _q, _s: [found], lambda _m: raw, {"book-a": "Book A"})
    request = QueryRequest(question="What are the signs of fictitis?", species=species)
    out = answer_query(request, MemoryAuditSink(BUNDLE), draft_source=source).model_dump(mode="json")
    return f"{out['kind']}: {json.dumps(out)}"


# ------------------------------------------------------------------------------ newly shown


def test_a_sign_from_a_passage_about_dogs_is_shown_for_a_dog() -> None:
    assert ask(f"Fictitis is uncommon in dogs. {SIGNS}", SIGNS).startswith("answer")


def test_a_heading_that_names_the_dog_is_enough() -> None:
    assert ask(SIGNS, SIGNS, section="Fictitis in dogs").startswith("answer")


# ------------------------------------------------------------------------------ still refused


def test_a_passage_that_names_no_animal_is_not_shown_for_a_dog() -> None:
    assert ask(SIGNS, SIGNS).startswith("no_evidence")


def test_a_passage_about_cats_only_is_not_shown_for_a_dog() -> None:
    assert ask(f"Fictitis is uncommon in cats. {SIGNS}", SIGNS).startswith("no_evidence")


def test_a_cat_heading_over_a_passage_is_not_shown_for_a_dog() -> None:
    assert ask(SIGNS, SIGNS, section="Fictitis in cats").startswith("no_evidence")


def test_a_claim_about_another_animal_is_not_shown() -> None:
    body = "Fictitis affects dogs and cats. Cats show lethargy."
    assert ask(body, "Cats show lethargy.").startswith("no_evidence")


def test_a_dose_still_needs_the_animal_where_the_dose_is() -> None:
    out = ask(
        "Fictitis is uncommon in dogs.\n\nGive fictimab 5 mg/kg orally once daily.",
        "Give fictimab 5 mg/kg orally once daily.",
    )
    assert "5 mg/kg" not in out


def test_a_dose_from_a_passage_that_names_no_animal_is_not_shown() -> None:
    assert "5 mg/kg" not in ask(
        "Give fictimab 5 mg/kg orally once daily.", "Give fictimab 5 mg/kg orally once daily."
    )


def test_a_dose_for_cats_is_not_shown_for_a_dog() -> None:
    dose = "Cats: fictimab 5 mg/kg orally once daily."
    assert "5 mg/kg" not in ask(dose, dose)


# ------------------------------------------------------------------------------ unchanged


def test_without_a_species_a_plain_claim_is_shown_as_before() -> None:
    assert ask(SIGNS, SIGNS, species=None).startswith("answer")


def test_only_a_claim_with_a_dose_carries_the_asked_animal() -> None:
    passages = [Passage(source_id="p1", text="x", section=None)]
    raw = json.dumps(
        {
            "answerable": True,
            "claims": [
                {"text": SIGNS, "quote": SIGNS, "passage": 1},
                {"text": "Give 5 mg/kg daily.", "quote": "Give 5 mg/kg daily.", "passage": 1},
            ],
            "conflict": None,
        }
    )
    plain, dose = read_reply(raw, passages, Species.DOG).claims
    assert (plain.species, dose.species) == (None, Species.DOG)
