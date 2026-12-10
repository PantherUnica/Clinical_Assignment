# ruff: noqa: E501
"""Cutting a book sentence out must not change what it says (second independent review, 2026-12-10).

Each passage holds a warning, another drug, another species or a heading that turns the quote round. The
answer must show it too, or show nothing: `show` is what the answer must contain, None means no answer.
"""

from __future__ import annotations

from typing import Any

import pytest

from vetai.audit import MemoryAuditSink
from vetai.bundle import BUNDLE
from vetai.contracts import Claim, QueryRequest, Species
from vetai.contracts.evidence import Citation, LicenceStatus
from vetai.contracts.verification import Passage, RejectReason
from vetai.pipeline import Draft, answer_query
from vetai.verify.excerpt import book_words, holds_a_dose, same_words, warns
from vetai.verify.prepare import prepare

pytestmark = pytest.mark.safety

F = "Fictozolam"
D50 = ("Dogs: 50 mg/kg PO", "Dogs: fictozolam 50 mg/kg PO.")
C20 = ("Cats: 20 mg/kg PO", "Cats: fictozolam 20 mg/kg PO.")
RENAL = ("Renal disease", "Fictozolam for renal disease.")
CAT_RENAL = ("CATS WITH RENAL DISEASE", "Fictozolam for cats with renal disease.")


def ask(
    text: str,
    *claims: tuple[str, str],
    section: str | None = F,
    species: str | None = "dog",
    writer: Any = None,
) -> tuple[Any, MemoryAuditSink]:
    sink = MemoryAuditSink(BUNDLE)
    citation = Citation(
        source_id="s",
        title="T",
        pdf_page_start=1,
        pdf_page_end=1,
        quote="placeholder",
        licence=LicenceStatus.CLEARED,
    )
    draft = Draft(
        [
            Claim(claim_id=f"c{n}", text=said, quote=quote, source_ids=["s"])
            for n, (quote, said) in enumerate(claims)
        ],
        [Passage(source_id="s", text=text, section=section)],
        {"s": citation},
    )
    request = QueryRequest(question="What about fictozolam?", species=species)
    return answer_query(request, sink, draft_source=lambda _: draft, writer=writer), sink


# name: (passage, claim, species asked about, what the answer must show, or None)
CUTS: dict[str, tuple[str, tuple[str, str], str, str | None]] = {
    "LD50 heading": ("Toxic doses (LD50): Dogs: 50 mg/kg PO. Cats: 20 mg/kg PO.", C20, "cat", "Toxic doses (LD50)"),
    "overdose heading": ("Overdose: Dogs: 90 mg/kg PO. Oral route: Cats: 20 mg/kg PO.", C20, "cat", "Overdose"),
    "toxicity in capitals": ("TOXICITY Vomiting is common. Dogs: 50 mg/kg PO.", D50, "dog", "TOXICITY"),
    "contraindications with no colon": (
        "Indications: Sedation. Contraindications Hepatic disease. Renal disease.",
        RENAL,
        "dog",
        "Contraindications Hepatic disease.",
    ),
    "contraindications with a bracket": (
        "Indications: Sedation. Contraindications (see table 3): Hepatic disease. Renal disease.",
        RENAL,
        "dog",
        "Contraindications (see table 3)",
    ),
    "section word in a capital sentence": (
        "NEVER GIVE HIGH DOSES TO CATS WITH RENAL DISEASE.",
        CAT_RENAL,
        "cat",
        "NEVER GIVE HIGH DOSES",
    ),
    "section word in a capital order": (
        "DO NOT START TREATMENT IN CATS WITH RENAL DISEASE.",
        CAT_RENAL,
        "cat",
        "DO NOT START TREATMENT",
    ),
    "capital warning after": ("Dogs: 50 mg/kg PO. DO NOT USE IN COLLIES.", D50, "dog", "DO NOT USE IN COLLIES"),
    "bracketed warning after": ("Dogs: 50 mg/kg PO. (Do not use in collies.)", D50, "dog", "(Do not use"),
    "contra-indicated after": ("Dogs: 50 mg/kg PO. Contra-indicated in collies.", D50, "dog", "Contra-indicated"),
    "fatal after": ("Dogs: 50 mg/kg PO. Fatal in collies.", D50, "dog", "Fatal in collies"),
    "must not after": ("Dogs: 50 mg/kg PO. Must not be given to collies.", D50, "dog", "Must not be given"),
    "deaths after": ("Dogs: 50 mg/kg PO. Deaths have followed this dose.", D50, "dog", "Deaths have"),
    "lethal before": ("The doses below are lethal. Dogs: 50 mg/kg PO.", D50, "dog", "are lethal"),
    "lethal exclamation before": ("Lethal! Dogs: 50 mg/kg PO.", D50, "dog", "Lethal!"),
    "obsolete before": ("The regimen is obsolete. Dogs: 50 mg/kg PO.", D50, "dog", "obsolete"),
    "alternative drug before": (
        "If this fails, placebrine can be tried. The dose in dogs is 50 mg/kg PO.",
        ("The dose in dogs is 50 mg/kg PO", "The fictozolam dose in dogs is 50 mg/kg PO."),
        "dog",
        None,
    ),
    "other drug before": ("Placebrine may help. Dogs: 50 mg/kg PO.", D50, "dog", None),
    "next monograph": (
        "Dogs: 1 mg/kg IV. Placebrine (Brand) Indications: Sedation. Dogs: 50 mg/kg PO.",
        D50,
        "dog",
        None,
    ),
    "chunk starts mid-thought": (
        "It is given to dogs at 50 mg/kg PO.",
        ("It is given to dogs at 50 mg/kg PO", "Fictozolam is given to dogs at 50 mg/kg PO."),
        "dog",
        None,
    ),
    "species named before, none shown": (
        "Dogs with pain respond well to several drugs. Paracetamol is a good choice.",
        ("Paracetamol is a good choice", "Paracetamol is a good choice."),
        "cat",
        None,
    ),
    "percent, species named before": (
        "In dogs, ticks are common. Apply the 45% permethrin solution.",
        ("Apply the 45% permethrin solution", "Apply the 45% permethrin solution."),
        "cat",
        None,
    ),
    "cc dose": (
        "In dogs, shock is common. Give 90 cc/kg of fluid IV.",
        ("Give 90 cc/kg of fluid IV", "Give 90 cc/kg of fluid IV."),
        "cat",
        None,
    ),
    "dose in words": (
        "In dogs, pain is common. Give five mg per kg PO.",
        ("Give five mg per kg PO", "Give five mg per kg PO."),
        "cat",
        None,
    ),
    "hyphenated dose": (
        "In dogs, pain is common. Give one 500-mg dose PO.",
        ("Give one 500-mg dose PO", "Give one 500-mg dose PO."),
        "cat",
        None,
    ),
    "vial": ("In dogs, pain is common. Give one vial IV.", ("Give one vial IV", "Give one vial IV."), "cat", None),
    "reference numbers with a dash": (
        f"Fictozolam is sedative in dogs [1{chr(0x2013)}3].",
        ("Fictozolam is sedative in dogs", "Fictozolam is sedative in dogs."),
        "dog",
        None,
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", sorted(CUTS))
def test_a_cut_never_changes_what_the_book_says(name: str) -> None:
    text, claim, species, show = CUTS[name]
    response, _ = ask(text, claim, species=species)
    if show is None:
        assert response.kind == "no_evidence"
    else:
        assert response.kind == "answer" and show in response.answer, response
        assert show in response.citations[0].quote


# ---------------------------------------------------------------- one test for each guard

PLAIN = "Fictozolam is sedative in dogs."


def quoted(text: str, quote: str = "Fictozolam is sedative in dogs", **kwargs: Any) -> Any:
    claim = Claim(claim_id="c", text="x", quote=quote, source_ids=["s"])
    return book_words(prepare(Passage(source_id="s", text=text, section=F)), claim, **kwargs)


def test_the_whole_sentence_is_shown_and_not_the_next_plain_one() -> None:
    assert quoted(f"Intro words here. {PLAIN} Store in a cool place.").text == PLAIN


def test_a_sentence_that_leans_on_the_one_before_is_shown_with_it() -> None:
    shown = quoted("Fictozolam has a short action. It is sedative in dogs.", "It is sedative in dogs").text
    assert shown == "Fictozolam has a short action. It is sedative in dogs."


def test_an_abbreviation_does_not_end_the_sentence() -> None:
    shown = quoted("Fictozolam is sedative in dogs approx. Two hours later it ends.").text
    assert shown == "Fictozolam is sedative in dogs approx. Two hours later it ends."


def test_a_list_too_long_to_show_is_cut_at_a_bullet_and_marked() -> None:
    shown = quoted("Fictozolam is sedative in dogs • " + "store it cool • " * 120 + "end.").text
    assert shown.endswith("…") and len(shown) < 1_200


def test_a_list_whose_hidden_part_warns_is_not_shown() -> None:
    text = "Fictozolam is sedative in dogs • " + "store it cool • " * 120 + "never use in collies."
    assert quoted(text).reason is RejectReason.NO_CLEAR_CONTEXT


def test_a_dose_is_shown_back_to_the_species_it_is_for() -> None:
    text = "Fictozolam in dogs is well known. Give 50 mg/kg PO."
    assert quoted(text, "Give 50 mg/kg PO", asked=Species.DOG).text == text
    assert quoted(text, "Give 50 mg/kg PO", asked=Species.CAT).reason is RejectReason.SPECIES_MISMATCH
    assert quoted(text, "Give 50 mg/kg PO").reason is RejectReason.SPECIES_NOT_BOUND


def test_a_dose_under_a_heading_the_code_does_not_know_is_not_shown() -> None:
    text = "Dogs tolerate fictozolam well.\nHens: Give 50 mg/kg PO."
    assert quoted(text, "Give 50 mg/kg PO", asked=Species.DOG).reason is RejectReason.SPECIES_NOT_BOUND


@pytest.mark.parametrize("section", [None, "Chapter 12 Respiratory disease", "16 - Blood-Modifying Drugs"])
def test_a_dose_whose_drug_is_not_named_is_not_shown(section: str | None) -> None:
    claim = ("Dogs: 50 mg/kg PO", "Dogs: 50 mg/kg PO.")
    assert ask("Dogs: 50 mg/kg PO.", claim, section=section)[0].kind == "no_evidence"


def test_no_dose_is_shown_before_the_species_is_known() -> None:
    claim = ("Dogs: 50 mg/kg PO", "Dogs: 50 mg/kg PO.")
    assert ask("Dogs: 50 mg/kg PO.", claim, species=None)[0].kind == "no_evidence"


def test_a_dose_is_held_back_when_its_warning_could_not_be_shown() -> None:
    response, sink = ask(
        "Dogs: 50 mg/kg PO. Keep it cool. Fictozolam is fatal in collie dogs [2].",
        D50,
        ("Fictozolam is fatal in collie dogs", "Fictozolam is fatal in collie dogs."),
    )
    assert response.kind == "no_evidence"
    record = [r for r in sink.all_records() if r.stage == "output_recheck"][-1]
    assert record.content()["payload"]["mode"] == "warning_withheld"


def test_brackets_in_a_section_name_do_not_read_as_markers() -> None:
    response, _ = ask(PLAIN, ("Fictozolam is sedative in dogs", PLAIN), section="Fictozolam [2]")
    assert response.answer.startswith("- Fictozolam (2): ")


def test_digits_after_a_marker_are_not_shown() -> None:
    plain = "Fictozolam solution has a pale yellow colour."
    response, _ = ask(
        plain, (plain.rstrip("."), plain), section=None, writer=lambda *_: f"{plain[:-1]} [1] 500."
    )
    assert "500" not in response.answer


REORDERED = [
    ("Fictozolam helps shock and worsens sepsis.", "Fictozolam worsens shock and helps sepsis."),
    ("Fictozolam blinds collies and spares greyhounds.", "Fictozolam spares collies and blinds greyhounds."),
    ("Placebrine inhibits fictozolam.", "Fictozolam inhibits placebrine."),
    ("Fictozolam hardly works.", "Fictozolam works hard."),
]


@pytest.mark.parametrize(("source", "said"), REORDERED)
def test_a_writer_may_not_reorder_the_books_words(source: str, said: str) -> None:
    assert not same_words(source, said)
    response, _ = ask(
        source, (source.rstrip("."), source), section=None, writer=lambda *_: f"{said[:-1]} [1]."
    )
    assert said.rstrip(".") not in response.answer


def test_what_warns_and_what_gives_a_dose() -> None:
    assert warns("Contra-indicated in collies.") and warns("Use only in dogs.") and not warns("It is yellow.")
    for text in ("five mg per kg", "90 cc/kg", "one 500-mg dose", "one vial", "45% solution"):
        assert holds_a_dose(text), text
    assert not holds_a_dose("It is a yellow solution.")
