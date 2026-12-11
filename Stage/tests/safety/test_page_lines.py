"""A page is read line by line, and a page whose order is doubtful says so (P2-T02.1).

Read across two columns and a dose in the right one can land under a species in the left one. Made-up text.
"""

from __future__ import annotations

from typing import Any

import pytest

from vetai.knowledge.pages import (
    Line,
    margin_lines,
    missing_share,
    ocr_lines,
    order_doubtful,
    order_jumps,
    page_lines,
)

pytestmark = pytest.mark.safety

PAGE = (200.0, 100.0)


def line(text: str, x0: float, y0: float, x1: float | None = None) -> Line:
    return Line(text, 9.0, False, False, (x0, y0, x0 + 80 if x1 is None else x1, y0 + 9))


def span(text: str, size: float = 9.0, flags: int = 0, font: str = "Plain") -> dict[str, Any]:
    return {"text": text, "size": size, "flags": flags, "font": font}


def test_lines_keep_their_breaks_size_and_boldness() -> None:
    page = {
        "blocks": [
            {"lines": [{"spans": [span("TOXIC DOSES", 12.0, 16)], "bbox": (0, 0, 80, 12)}]},
            {"lines": [{"spans": [span("Dogs: "), span("50 mg/kg")], "bbox": (0, 20, 80, 29)}]},
            {"lines": [{"spans": [span("  ")], "bbox": (0, 40, 80, 49)}]},
            {"image": b""},
        ]
    }
    heading, dose = page_lines(page)
    assert (heading.text, heading.size, heading.bold) == ("TOXIC DOSES", 12.0, True)
    assert (dose.text, dose.size, dose.bold, dose.raised_digit) == ("Dogs: 50 mg/kg", 9.0, False, False)


def test_a_raised_footnote_number_is_flagged() -> None:
    """Otherwise "5 mg" with footnote 2 reads as "5 mg2", and "1" with footnote 0 as "10"."""
    [one] = page_lines(
        {"blocks": [{"lines": [{"spans": [span("Dogs: 1"), span("0", 6, 1)], "bbox": (0, 0, 9, 9)}]}]}
    )
    assert one.raised_digit


def test_columns_read_one_after_the_other_are_trusted() -> None:
    head = line("Heading over both columns", 0, 0, 190)
    left = [line("left", 0, y) for y in (20, 30, 40)]
    right = [line("right", 110, y) for y in (20, 30, 40)]
    assert not order_doubtful([head, *left, *right], *PAGE)
    assert not order_doubtful([*left, *right, line("Wide", 0, 60, 190), line("left", 0, 70)], *PAGE)
    page_number, running_head = line("12", 110, 94), line("Chapter 3", 110, -3)
    assert not order_doubtful([page_number, running_head, *left, *right], *PAGE)
    three = [line(t, x, y, x + 50) for t, x in (("a", 10), ("b", 70), ("c", 130)) for y in (20, 30, 40)]
    assert not order_doubtful(three, *PAGE)
    assert not order_doubtful([], *PAGE)


@pytest.mark.parametrize(
    "lines",
    [
        [line("Dogs", 0, 20), line("Cats", 110, 20), line("50", 0, 30), line("5", 110, 30)],  # read across
        [line("Cats", 110, 20), line("Dogs", 0, 20)],  # right column first
        [line("second", 0, 40), line("first", 0, 20)],  # upwards
        [line("a", 10, 20, 60), line("c", 130, 20, 180), line("b", 70, 20, 120)],  # third column second
    ],
)
def test_a_doubtful_order_is_flagged(lines: list[Line]) -> None:
    assert order_doubtful(lines, *PAGE)


def test_a_scanned_page_keeps_its_lines() -> None:
    assert [x.text for x in ocr_lines("DOSES\n\n Dogs: 5 mg \n")] == ["DOSES", "Dogs: 5 mg"]


def test_words_lost_from_a_page_are_measured() -> None:
    lines = [line("Dogs: hyphen-", 0, 0), line("ated 50 mg", 0, 10)]
    assert missing_share("Dogs: hyphenated 50 mg", lines) == 0.0
    assert missing_share("Dogs: placebrine", lines) == 0.5
    assert missing_share("", lines) == 0.0


def test_the_line_where_the_order_jumps_is_found() -> None:
    """Only the passage from there on is doubtful, not the whole page."""
    read = [line("a", 0, 20), line("a", 0, 30), line("b", 110, 20), line("a again", 0, 25), line("a", 0, 35)]
    assert order_jumps(read, *PAGE) == [3]
    assert margin_lines([line("12", 110, 94), line("a", 0, 20)], *PAGE) == [0]


def test_a_bullet_in_a_symbol_font_is_not_read_as_a_letter() -> None:
    spans = [span("r ", font="LCIRCLE10"), span("Dogs: r 50 mg")]
    [one] = page_lines({"blocks": [{"lines": [{"spans": spans, "bbox": (0, 0, 9, 9)}]}]})
    assert one.text == "\N{BULLET} Dogs: r 50 mg"
