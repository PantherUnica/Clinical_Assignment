"""Each page's chapter, so that a short passage can be found by the disease or drug it is about (P2-T04.3).

A page can hold the end of one chapter and the start of the next, so this is for finding passages only.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any


def chapters(bookmarks: Iterable[tuple[int, str, int]], pages: Iterable[dict[str, Any]]) -> dict[int, str]:
    """PDF page: its chapter. Bookmarks are (level, title, page), in the book's order."""
    at: dict[int, str] = {}
    path: list[str] = []
    for level, title, number in bookmarks:
        path = [*path[: level - 1], " ".join(title.split())]
        at[number] = " > ".join(path[-2:])[:150]
    out: dict[int, str] = {}
    now = ""
    last = 0
    for page in pages:
        number = page["pdf_page"]
        for n in range(last + 1, number + 1):
            now = at.get(n, now)
        last = number
        margin = (re.sub(r"[\W\d]+", " ", page["lines"][n]["text"]).strip() for n in page["margin"])
        head = " ".join([h for h in margin if 3 < len(h) < 60][:2])
        if chapter := " | ".join(x for x in (now, head) if x):
            out[number] = chapter
    return out
