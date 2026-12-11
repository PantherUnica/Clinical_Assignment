"""The PoC's multi-book questions, for measuring retrieval (P2-T04.1).

9 development questions and 31 test ones. The test ones are refused unless the caller passes `gate=True`:
they are scored once, at the end of Phase 2.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from vetai.evaluation.datasets import DatasetError, HeldOutError
from vetai.knowledge.corpus import POC

QUESTIONS = POC / "eval" / "multibook" / "questions.jsonl"
SHA256 = "4dd644b2a3e34be1784fe09f42a7a2d5b890b414e1d95188aa42a9dc8488bd79"


def load_questions(split: str = "dev", *, gate: bool = False) -> list[dict[str, Any]]:
    """The answerable questions of a split: those that name the books an answer needs."""
    if split != "dev" and not gate:
        raise HeldOutError("the test questions are scored once, at the Phase 2 gate")
    # Line endings depend on how git checked the file out, so they are not part of the hash.
    data = QUESTIONS.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise DatasetError("the PoC question file has changed")
    rows = [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]
    return [r for r in rows if r["split"] == split and r["required_books"]]


def required_book_recall(required: list[str], found: list[str]) -> float:
    return len(set(required) & set(found)) / len(set(required))
