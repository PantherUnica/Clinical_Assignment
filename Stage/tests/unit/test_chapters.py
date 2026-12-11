"""Each page's chapter, from the PDF's bookmarks and running heads (P2-T04.3). Made-up text."""

from __future__ import annotations

import pytest

from vetai.knowledge.chapters import chapters

pytestmark = pytest.mark.unit


def page(number: int, *lines: str, margin: tuple[int, ...] = ()) -> dict[str, object]:
    return {"pdf_page": number, "margin": list(margin), "lines": [{"text": t} for t in lines]}


def test_a_page_has_the_last_two_bookmarks_above_it_and_its_running_head() -> None:
    toc = [(1, "Skin", 1), (2, "Mites", 2), (3, "Demodex", 3), (1, "Eyes", 5)]
    pages = [page(1), page(2, "32  SKIN DISEASE", "Text.", margin=(0,)), page(4), page(6, "61", margin=(0,))]
    assert chapters(toc, pages) == {
        1: "Skin",
        2: "Skin > Mites | SKIN DISEASE",
        4: "Mites > Demodex",
        6: "Eyes",
    }


def test_a_book_without_bookmarks_has_no_chapters() -> None:
    assert chapters([], [page(1, "Text.")]) == {}
