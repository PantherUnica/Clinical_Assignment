"""Page text that keeps its lines, so that headings can still be seen (P2-T02.1).

Each line keeps its size, boldness and place. Nothing is reworded or repaired: what cannot be trusted is
flagged, and later steps withhold it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

_SUPERSCRIPT, _BOLD = 1, 16  # PyMuPDF span flags
_SYMBOL_FONTS = {"LCIRCLE10", "MSAM10"}  # bullets whose letter code is not what is printed: "r" for a circle
_GAP = 2.0  # points: lines may overlap this much and still be in separate columns
_MARGIN_X, _MARGIN_Y = 0.05, 0.07  # of the page


@dataclass(frozen=True)
class Line:
    text: str
    size: float
    bold: bool
    raised_digit: bool  # holds a digit set as superscript: a footnote number or a power, easily misread
    box: tuple[float, float, float, float] | None  # left, top, right, bottom; None on a scanned page


def page_lines(page: dict[str, Any]) -> list[Line]:
    """The lines of a page as PyMuPDF gives them (`get_text("dict")`), in its order."""
    out = []
    for block in page["blocks"]:
        for raw in block.get("lines", []):
            spans = [s for s in raw["spans"] if s["text"].strip()]
            if not spans:
                continue
            out.append(
                Line(
                    text=" ".join("".join(_read(s) for s in raw["spans"]).split()),
                    size=round(max(s["size"] for s in spans), 1),
                    bold=all(s["flags"] & _BOLD or "bold" in s["font"].lower() for s in spans),
                    raised_digit=any(
                        s["flags"] & _SUPERSCRIPT and re.search(r"\d", s["text"]) for s in spans
                    ),
                    box=(raw["bbox"][0], raw["bbox"][1], raw["bbox"][2], raw["bbox"][3]),
                )
            )
    return out


def _read(span: dict[str, Any]) -> str:
    text: str = span["text"]
    return re.sub(r"\S", "\N{BULLET}", text) if span["font"] in _SYMBOL_FONTS else text


def ocr_lines(text: str) -> list[Line]:
    """The lines of a scanned page's saved text. Size and boldness are not known."""
    return [Line(" ".join(t.split()), 0.0, False, False, None) for t in text.splitlines() if t.strip()]


def order_jumps(lines: list[Line], width: float, height: float) -> list[int]:
    """The lines where the reading order jumps: not down one column, then down the next one to its right.

    Going back to the left is trusted only well below everything read so far (a new part of the page). So
    reading across columns is a jump, and so is a table row. Lines in the page's margins, such as page
    numbers, are ignored: they are often first or last in the file.
    """
    out: list[int] = []
    before: tuple[float, float, float, float] | None = None
    lowest = float("-inf")
    for n, line in enumerate(lines):
        if line.box is None or _in_margin(line.box, width, height):
            continue
        left, top, right, low = line.box
        if before is not None:
            tall = low - top
            to_the_left = right <= before[0] + _GAP
            to_the_right = left >= before[2] - _GAP
            if (to_the_left and top < lowest + tall) or (
                not to_the_left and not to_the_right and top < before[1] - tall
            ):
                out.append(n)
                lowest = low
        before, lowest = line.box, max(lowest, low)
    return out


def order_doubtful(lines: list[Line], width: float, height: float) -> bool:
    return bool(order_jumps(lines, width, height))


def margin_lines(lines: list[Line], width: float, height: float) -> list[int]:
    return [n for n, line in enumerate(lines) if line.box and _in_margin(line.box, width, height)]


def _in_margin(box: tuple[float, float, float, float], width: float, height: float) -> bool:
    left, top, right, low = box
    return (
        low < _MARGIN_Y * height
        or top > (1 - _MARGIN_Y) * height
        or right < _MARGIN_X * width
        or left > (1 - _MARGIN_X) * width
    )


def missing_share(reference: str, lines: list[Line]) -> float:
    """The share of the reference's words that the lines do not hold, joining words split at a line end."""
    text = re.sub(r"-\n(?=\w)", "", "\n".join(x.text for x in lines)).lower()
    words = re.findall(r"\w+", reference.lower())
    have = set(re.findall(r"\w+", text))
    return sum(w not in have for w in words) / len(words) if words else 0.0
