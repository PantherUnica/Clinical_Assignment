"""Passages built from a book's lines (P2-T02.2).

A passage is whole sentences under one heading. Where the reading order jumps, or at a heading, a passage
ends. Nothing is reworded or repaired. A passage that could mislead by itself is marked not showable, with
the reason, and is never shown.
"""

from __future__ import annotations

import hashlib
import re
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Any

from vetai.knowledge.corpus import damaged_number
from vetai.verify.excerpt import LEANS

TARGET, LONGEST = 1_500, 3_000  # characters: a passage is cut at the first sentence end after TARGET
_HEADING_SIZE = 1.15  # a line this much bigger than the body text is a heading
_HEADING_LONGEST = 100
_BULLETS = "\N{BULLET}\N{WHITE BULLET}\N{BLACK SQUARE}\N{WHITE SQUARE}\N{BLACK SMALL SQUARE} "
_SAYS_SOMETHING = re.compile(
    r"\b(?:not|never|avoid|only|caution|warning|stop|withhold|must|reduce|double|halve|do|give|use)\b"
    r"|(?<!^)\d|:\s*\S",
    re.IGNORECASE,
)
_UNREADABLE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\ufffd\ue000-\uf8ff]")

_ENDS = re.compile(r"[.!?][)\]\"'\N{RIGHT DOUBLE QUOTATION MARK}]*$")
_SENTENCE_END = re.compile(r"[.!?][)\]\"'\N{RIGHT DOUBLE QUOTATION MARK}]*\s+(?=[\"'(\[]?[A-Z])")
# A full stop after one of these is not the end of a sentence. Missing one only means a passage is withheld.
_ABBREVIATIONS = frozenset(
    [
        "dr",
        "mr",
        "mrs",
        "ms",
        "prof",
        "vs",
        "approx",
        "ca",
        "cf",
        "fig",
        "figs",
        "vol",
        "no",
        "nos",
        "ed",
        "eds",
        "spp",
        "sp",
        "e.g",
        "i.e",
        "etc",
        "p",
        "pp",
        "resp",
        "i.v",
        "i.m",
        "s.c",
        "p.o",
        "q",
        "min",
        "max",
        "approx.",
        "avg",
        "wt",
        "pt",
        "pts",
    ]
)


@dataclass(frozen=True)
class SourceLine:
    """One line of a page, as `scripts/extract_pages.py` wrote it."""

    text: str
    size: float
    bold: bool
    raised_digit: bool
    page: int
    ocr: bool
    jump: bool  # the reading order jumps just before this line


@dataclass(frozen=True)
class Built:
    passage_id: str
    section: str | None
    text: str
    page_start: int
    page_end: int
    ocr: bool
    reasons: tuple[str, ...]  # why it is not showable; empty if it is
    above: str | None = None  # the larger headings above its own, only for ruling out other species

    @property
    def showable(self) -> bool:
        return not self.reasons

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


def read_lines(page: dict[str, Any]) -> Iterator[SourceLine]:
    """The lines of a page that are text: not its margins (page numbers, running heads)."""
    margin, jumps = set(page["margin"]), set(page["jumps"])
    for n, raw in enumerate(page["lines"]):
        if n in margin:
            continue
        yield SourceLine(
            raw["text"],
            raw["size"],
            raw["bold"],
            raw["raised_digit"],
            page["pdf_page"],
            page["ocr"],
            n in jumps,
        )


def body_size(lines: Iterable[SourceLine]) -> float:
    sizes: Counter[float] = Counter()
    for line in lines:
        sizes[line.size] += len(line.text)
    return sizes.most_common(1)[0][0] if sizes else 0.0


def is_heading(line: SourceLine, body: float) -> bool:
    if line.ocr or len(line.text) > _HEADING_LONGEST or _ENDS.search(line.text):
        return False
    # A bold warning or dose is text. As a heading it would be lost from the passage it belongs to.
    if len(line.text.split()) > 2 and _SAYS_SOMETHING.search(line.text):
        return False
    return line.bold or line.size >= body * _HEADING_SIZE


def build(book_id: str, lines: Iterable[SourceLine], body: float) -> Iterator[Built]:
    section: str | None = None
    open_headings: list[tuple[float, str]] = []  # (size, text), each smaller than the one before
    unit: list[SourceLine] = []
    doubtful = False  # after a jump, until the next heading: the heading above may belong elsewhere
    last_was_heading = False
    count = 0

    def flush() -> Iterator[Built]:
        nonlocal count
        for text, start, end, ocr, raised, table in _passages(unit):
            reasons = _reasons(text, doubtful, ocr, raised, table)
            above = " > ".join(t for _, t in open_headings if t not in (section or ""))[:300] or None
            yield Built(f"{book_id}:{count:06d}", section, text, start, end, ocr, reasons, above)
            count += 1
        unit.clear()

    for line in lines:
        if line.jump:
            yield from flush()
            doubtful, last_was_heading = True, False
            open_headings.clear()
        if is_heading(line, body):
            yield from flush()
            heading = line.text
            if last_was_heading and open_headings and open_headings[-1][0] == line.size:
                heading = f"{open_headings.pop()[1]} {heading}"  # one heading on two lines
            while open_headings and open_headings[-1][0] <= line.size:
                open_headings.pop()
            open_headings.append((line.size, heading))
            section = f"{section} {line.text}" if last_was_heading and section else line.text
            section = section[:300]
            doubtful, last_was_heading = False, True
            continue
        last_was_heading = False
        unit.append(line)
    yield from flush()


def _passages(unit: list[SourceLine]) -> Iterator[tuple[str, int, int, bool, bool, bool]]:
    """(text, first page, last page, scanned, has a raised digit, is a table) for each passage of a unit."""
    if not unit:
        return
    text, starts = _join(unit)
    if not text:
        return
    cuts = [0, *(_cuts(text)), len(text)]
    begin = 0
    for end in cuts[1:]:
        if end < len(text) and (end - begin < TARGET or LEANS.match(text, end)):
            continue
        if end <= begin:
            continue
        piece = text[begin:end].strip().lstrip(_BULLETS)  # a list's bullet is not part of its first sentence
        if piece:
            # The lines this piece covers: from the line the first character is in, to the last one's.
            covered = unit[bisect_right(starts, begin) - 1 : bisect_left(starts, end)]
            yield (
                piece,
                covered[0].page,
                covered[-1].page,
                any(x.ocr for x in covered),
                any(x.raised_digit for x in covered),
                _is_table(covered),
            )
        begin = end


def _join(unit: list[SourceLine]) -> tuple[str, list[int]]:
    """The lines as running text, and where each line starts in it."""
    out, starts = "", []
    for line in unit:
        # Join a word split at the line's end only if letters are on both sides: "0.5-" and "1 mg" are not.
        if re.fullmatch(r"[a-z]-", out[-2:]) and re.match(r"[a-z]", line.text):
            out = out[:-1]
        elif out:
            out += " "
        starts.append(len(out))
        out += line.text.replace("\x00", "\ufffd")  # the database cannot hold a null character
    return out, starts


def _cuts(text: str) -> list[int]:
    """Where sentences end: the position of the next sentence's first character."""
    out = []
    for m in _SENTENCE_END.finditer(text):
        before = text[max(0, m.start() - 40) : m.start()].split()  # 40 characters: the last word
        word = before[-1].lower().strip("(\"'") if before else ""
        if word in _ABBREVIATIONS or re.fullmatch(r"[a-z]", word):
            continue
        out.append(m.end())
    return out


def _is_table(lines: list[SourceLine]) -> bool:
    """Short lines, half of them with numbers: a table, whose rows and columns a passage would mix up."""
    short = sum(len(x.text) < 45 for x in lines)
    numbers = sum(bool(re.search(r"\d", x.text)) for x in lines)
    return len(lines) >= 4 and short > 0.5 * len(lines) and numbers >= 0.5 * len(lines)


def _reasons(text: str, doubtful: bool, ocr: bool, raised: bool, table: bool) -> tuple[str, ...]:
    out = []
    if doubtful:
        out.append("after_jump")
    if table:
        out.append("table")
    if raised:
        out.append("raised_digit")
    if ocr and re.search(r"\d", text):
        out.append("scanned_number")  # P2-D2: a misread digit on a scanned page cannot be seen
    if _UNREADABLE.search(text):
        out.append("unreadable_character")
    if damaged_number(text):
        out.append("damaged_number")
    if not text[:1].isupper() or not _ENDS.search(text):
        out.append("not_whole")
    if LEANS.match(text):
        out.append("leans")
    if len(text) > LONGEST:
        out.append("too_long")
    if len(text.split()) < 4:
        out.append("too_short")
    return tuple(out)


def opens_to_its_page(passage: Built, text_of_page: dict[int, str]) -> bool:
    """True if every word of the passage is on the pages it names (P2-T02.4)."""
    pages = " ".join(text_of_page.get(n, "") for n in range(passage.page_start, passage.page_end + 1))

    def letters(text: str) -> str:
        return re.sub(r"[-\s\x00\ufffd]+", "", text)

    return letters(passage.text) in letters(pages)
