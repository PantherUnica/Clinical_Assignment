"""The corpus audit counts and hashes correctly (P2-T01). All files and text here are made up."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from vetai.knowledge.corpus import (
    changed,
    damaged_number,
    duplicates,
    quality,
    register,
    starts_and_ends_whole,
)

pytestmark = pytest.mark.unit


@pytest.fixture
def books(tmp_path: Path) -> Path:
    entries = [{"book_id": i, "title": i, "edition": "", "file": f"{i}.pdf"} for i in ("a", "b", "c")]
    entries[2]["skip"] = True  # type: ignore[assignment]
    (tmp_path / "library_manifest.json").write_text(json.dumps({"books": entries}), encoding="utf-8")
    for name, content in (("a", b"one"), ("b", b"two"), ("c", b"one")):
        (tmp_path / f"{name}.pdf").write_bytes(content)
    return tmp_path


def test_a_duplicate_a_changed_byte_and_a_missing_file_are_found(books: Path) -> None:
    saved = register(books)
    assert duplicates(saved) == [["a", "c"]] and [b.skipped for b in saved] == [False, False, True]
    assert changed(saved, books) == []
    (books / "a.pdf").write_bytes(b"onf")
    (books / "b.pdf").unlink()
    assert changed(saved, books) == ["a", "b"]
    with pytest.raises(FileNotFoundError):
        register(books)


@pytest.mark.parametrize("text", ["Give 0.20.6 mg.", "Give 1O mg.", "Give l0 ml."])
def test_a_damaged_number_is_counted(text: str) -> None:
    assert damaged_number(text)


def test_a_good_number_is_not_counted() -> None:
    assert not damaged_number("Give 10 mg/kg twice daily.")


def test_whole_passages() -> None:
    assert starts_and_ends_whole("Fictozolam is yellow.")
    for text in ("fictozolam is yellow.", "Fictozolam is", ""):
        assert not starts_and_ends_whole(text)


def test_quality_counts() -> None:
    page = {"ocr": False, "text": "Fine.", "printed_page": "1", "chapter": "C", "section": None}
    bad = {"ocr": True, "text": " ", "printed_page": None, "chapter": None, "section": None}
    q = quality([page, bad], [{"text": "Whole."}, {"text": "cut off"}])
    assert (q.pages, q.ocr, q.empty, q.damaged, q.printed, q.chapter, q.section) == (2, 1, 1, 0, 1, 1, 0)
    assert (q.chunks, q.whole_chunks) == (2, 1)
