"""Corpus audit: which book files we hold, and how good the PoC's text of them is (P2-T01).

Reads the PoC's files and writes nothing there. Results are hashes and counts, never book text.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from vetai.config import STAGE_DIR
from vetai.text import match_key, normalise
from vetai.text.clinical import unreadable_number

POC = STAGE_DIR.parent / "PoC"
REGISTER = STAGE_DIR / "corpus" / "books.json"

# A letter read in place of a digit: "1O mg", "l0 ml".
_LETTER_IN_NUMBER = re.compile(r"\b(?=\w*\d)(?=\w*[OolI])[\dOolI.]{2,}\s?(?:mg|ml|mcg|kg|IU)\b")
_ENDS_WHOLE = re.compile(r"[.!?][)\]\"'\N{RIGHT DOUBLE QUOTATION MARK}]*\s*$")


@dataclass(frozen=True)
class BookFile:
    book_id: str
    title: str
    edition: str
    file: str
    sha256: str
    size: int
    skipped: bool


@dataclass(frozen=True)
class TextQuality:
    pages: int
    ocr: int
    empty: int
    damaged: int  # pages with at least one damaged number
    printed: int  # pages whose printed page number is known
    chapter: int
    section: int
    chunks: int
    whole_chunks: int  # chunks that start with a capital letter and end a sentence


def sha256_of(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def register(books_dir: Path) -> list[BookFile]:
    """Every file in the PoC's manifest, hashed. A missing file is an error."""
    manifest = json.loads((books_dir / "library_manifest.json").read_text(encoding="utf-8"))
    out = []
    for book in manifest["books"]:
        path = books_dir / book["file"]
        out.append(
            BookFile(
                book["book_id"],
                book["title"],
                book["edition"],
                book["file"],
                sha256_of(path),
                path.stat().st_size,
                bool(book.get("skip", False)),
            )
        )
    return out


def duplicates(books: Iterable[BookFile]) -> list[list[str]]:
    groups: dict[str, list[str]] = {}
    for book in books:
        groups.setdefault(book.sha256, []).append(book.book_id)
    return [ids for ids in groups.values() if len(ids) > 1]


def changed(saved: Iterable[BookFile], books_dir: Path) -> list[str]:
    """The books whose file is missing or differs from the register."""
    return [
        b.book_id
        for b in saved
        if not (books_dir / b.file).exists() or sha256_of(books_dir / b.file) != b.sha256
    ]


def damaged_number(text: str) -> bool:
    key = match_key(normalise(text).text)
    return bool(unreadable_number(key)) or _LETTER_IN_NUMBER.search(text) is not None


def starts_and_ends_whole(text: str) -> bool:
    return text[:1].isupper() and _ENDS_WHOLE.search(text) is not None


def quality(pages: Iterable[dict[str, Any]], chunks: Iterable[dict[str, Any]]) -> TextQuality:
    page_rows, chunk_rows = list(pages), list(chunks)
    return TextQuality(
        pages=len(page_rows),
        ocr=sum(bool(p["ocr"]) for p in page_rows),
        empty=sum(not p["text"].strip() for p in page_rows),
        damaged=sum(damaged_number(p["text"]) for p in page_rows),
        printed=sum(p["printed_page"] is not None for p in page_rows),
        chapter=sum(p["chapter"] is not None for p in page_rows),
        section=sum(p["section"] is not None for p in page_rows),
        chunks=len(chunk_rows),
        whole_chunks=sum(starts_and_ends_whole(c["text"]) for c in chunk_rows),
    )


def read_rows(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)
