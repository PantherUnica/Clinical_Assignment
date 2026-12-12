"""Passages keep what they need to be read safely, or say they cannot be shown (P2-T02.2). Made-up text."""

from __future__ import annotations

import time
from collections.abc import Iterator

import pytest

from vetai.knowledge.passages import (
    LONGEST,
    Built,
    SourceLine,
    build,
    opens_to_its_page,
    read_lines,
)

pytestmark = pytest.mark.safety

BODY = 9.0


def lines(*items: str | tuple[str, dict[str, object]]) -> Iterator[SourceLine]:
    """Text lines; a tuple gives a line's other properties. "# X" is a heading, "> X" a line after a jump."""
    for item in items:
        text, extra = (item, {}) if isinstance(item, str) else item
        jump = text.startswith("> ")
        heading = text.startswith("# ")
        text = text[2:] if jump or heading else text
        base: dict[str, object] = {
            "size": 12.0 if heading else BODY,
            "bold": heading,
            "raised_digit": False,
            "page": 1,
            "ocr": False,
            "jump": jump,
        }
        yield SourceLine(text=text, **{**base, **extra})  # type: ignore[arg-type]


def made(*items: str | tuple[str, dict[str, object]]) -> list[Built]:
    return list(build("b", lines(*items), BODY))


def test_a_heading_goes_with_the_text_below_it() -> None:
    warning, dose = made("# Toxic doses", "Vomiting is very common.", "# Doses", "Dogs: 50 mg/kg PO.")
    assert (warning.section, warning.text) == ("Toxic doses", "Vomiting is very common.")
    assert (dose.section, dose.text) == ("Doses", "Dogs: 50 mg/kg PO.")
    assert warning.showable and dose.showable


def test_a_heading_on_two_lines_is_one_section() -> None:
    [one] = made("# Contraindications and", "# warnings", "Do not use in cats.")
    assert one.section == "Contraindications and warnings"


def test_a_passage_after_a_jump_is_not_shown_until_a_heading() -> None:
    """The heading above it may belong to the other column."""
    before, after, fine = made(
        "# Toxic doses",
        "Dogs: 50 mg/kg PO.",
        "> Cats: 5 mg/kg PO.",
        "# Doses",
        "Horses: 2 mg/kg PO.",
    )
    assert before.showable and fine.showable and fine.section == "Doses"
    assert after.reasons == ("after_jump",)


def test_nothing_is_shown_across_a_jump() -> None:
    first, second = made("Give fictozolam to dogs", "> at 50 mg/kg PO. Cats do well.")
    assert "not_whole" in first.reasons and "after_jump" in second.reasons


@pytest.mark.parametrize(
    ("item", "reason"),
    [
        (("Dogs: 1 mg/kg PO.", {"raised_digit": True}), "raised_digit"),
        (("Dogs: 50 mg/kg PO.", {"ocr": True}), "scanned_number"),
        (("Dogs: 0.20.6 mg/kg PO.", {}), "damaged_number"),
        (("dogs do well on this drug.", {}), "not_whole"),
        (("Dogs do well on this drug", {}), "not_whole"),
        (("Dogs do well.", {}), "too_short"),
    ],
)
def test_a_passage_that_could_mislead_is_not_showable(
    item: tuple[str, dict[str, object]], reason: str
) -> None:
    [one] = made(item)
    assert reason in one.reasons and not one.showable


def test_a_scanned_page_without_a_number_can_be_shown() -> None:
    [one] = made(("Cats do well on this drug.", {"ocr": True}))
    assert one.showable and one.ocr


def test_a_table_is_not_showable() -> None:
    [one] = made("Drug Dose Species", "Alpha 5 mg dog", "Beta 10 mg cat", "Gamma 2 mg horse", "All are safe.")
    assert "table" in one.reasons


def test_a_split_word_is_joined_but_a_range_is_not() -> None:
    [one] = made("Fictozolam is seda-", "tive in dogs at 0.5-", "1 mg/kg PO.")
    assert one.text == "Fictozolam is sedative in dogs at 0.5- 1 mg/kg PO."


def test_an_abbreviation_does_not_end_a_sentence() -> None:
    long_text = "Give it to dogs vs. Cats. " + "Word is here. " * 300
    whole = made(long_text.strip())
    assert all(x.text.endswith(".") for x in whole)
    assert "Give it to dogs vs. Cats." in whole[0].text  # one sentence, not cut at "vs."


def test_passages_are_whole_sentences_and_short_enough() -> None:
    parts = made("Fictozolam is yellow. " * 400)
    assert len(parts) > 1
    assert all(len(p.text) <= LONGEST and p.text[0].isupper() and p.text.endswith(".") for p in parts)
    assert parts[0].passage_id == "b:000000" and parts[1].passage_id == "b:000001"


def test_a_sentence_across_pages_keeps_both_pages() -> None:
    [one] = made(("Fictozolam is", {"page": 4}), ("sedative in dogs.", {"page": 5}))
    assert (one.page_start, one.page_end, one.text) == (4, 5, "Fictozolam is sedative in dogs.")


def test_margins_are_left_out() -> None:
    page = {
        "pdf_page": 7,
        "ocr": False,
        "margin": [0],
        "jumps": [2],
        "lines": [
            {"text": t, "size": 9.0, "bold": False, "raised_digit": False} for t in ("12", "One.", "Two.")
        ],
    }
    got = list(read_lines(page))
    assert [(x.text, x.jump, x.page) for x in got] == [("One.", False, 7), ("Two.", True, 7)]


@pytest.mark.parametrize(
    "bold",
    ["Do not use in cats", "Not for use in collies", "Dogs: 50 mg/kg", "Reduce the dose in renal disease"],
)
def test_a_bold_warning_or_dose_stays_in_its_passage(bold: str) -> None:
    """Taken for a heading, it would be cut off from the dose above it."""
    [one] = made("Fictozolam is sedative in dogs.", (bold, {"bold": True}), "It is yellow.")
    assert bold in one.text


def test_an_unreadable_character_is_not_shown() -> None:
    for bad in (chr(0), chr(0xFFFD), chr(0xE000)):
        [one] = made(f"Fictozolam is given at 5{bad}mg once daily.")
        assert "unreadable_character" in one.reasons and chr(0) not in one.text


def test_a_passage_must_be_on_the_pages_it_names() -> None:
    [one] = made(("Fictozolam is seda-", {"page": 4}), ("tive in all dogs.", {"page": 5}))
    on = {4: "Fictozolam is seda-", 5: "tive in all dogs."}
    assert opens_to_its_page(one, on)
    assert not opens_to_its_page(one, {4: on[4]})
    assert not opens_to_its_page(one, {6: on[4] + on[5]})


def test_a_long_stretch_without_headings_is_quick() -> None:
    """A scanned book has no headings, so the whole of it is one stretch."""
    started = time.perf_counter()
    parts = made(*["Fictozolam is yellow and sweet."] * 40_000)
    assert len(parts) > 500 and time.perf_counter() - started < 10


def test_a_passage_may_start_at_a_bullet() -> None:
    [one] = made("\N{BULLET} Dogs do very well.", "\N{BULLET} Cats do not.")
    assert one.text == "Dogs do very well. \N{BULLET} Cats do not." and one.showable


def test_a_passage_does_not_start_with_a_sentence_that_leans_on_the_one_before() -> None:
    """Cut off from it, "It must not be repeated" no longer says what "it" is (safety review, Phase 2)."""
    parts = made(
        "Fictozolam is toxic to cats. " * 60 + "It must not be repeated within a day. Cats are small."
    )
    assert len(parts) > 1 and not any(p.text.startswith("It ") for p in parts)
    [alone] = made("It must not be repeated within a day.")
    assert alone.reasons == ("leans",)


def test_a_sub_heading_does_not_hide_the_larger_heading_above_it() -> None:
    """ "Treatment" under "Feline fictitis" is still about cats (safety review, Phase 2)."""
    big: dict[str, object] = {"size": 16.0, "bold": True}
    first, second, third = made(
        ("Feline fictitis", big),
        "Fictitis is a made-up disease.",
        "# Treatment",
        "Give fictozolam for a week.",
        ("Canine fictitis", big),
        "Fictitis is a made-up disease.",
    )
    assert (second.section, second.above) == ("Treatment", "Feline fictitis")
    assert first.above is None and third.above is None  # a heading as large ends what the first one covers


def test_a_jump_does_not_keep_the_headings_above() -> None:
    _, after = made(("Feline fictitis", {"size": 16.0}), "Cats get it.", "> Treatment is easy.", "# Doses")[
        :2
    ]
    assert after.above is None
