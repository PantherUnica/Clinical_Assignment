"""The PoC's multi-book questions, for measuring retrieval (P2-T04.1).

9 development questions and 31 test ones. The test ones are refused unless the caller passes `gate=True`:
they are scored once, at the end of Phase 2.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from vetai.config import local_root
from vetai.evaluation.datasets import DatasetError, HeldOutError, load_claim_set, load_manifest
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


_REPORTS = {"bsava": "BSAVA_formulary", "bw": "Blackwells_5min_consult"}
_BOOKS = {  # the PoC's first names for two books
    "bsava-formulations-document": "bsava-formulary",
    "blackwell-s-five-minute-veterinary-consult-canine-and-feline": "blackwell-5min-canine-feline",
}
_CHUNK = re.compile(r"(.+)_p(\d+)_\d+")


def load_page_questions() -> list[tuple[str, set[tuple[str, int]]]]:
    """Development questions about one book, each with the (book, page) that answered it in the PoC.

    Another page may answer as well, and the PoC's own search chose these, so they can compare our methods
    with each other but not with the PoC.
    """
    text: dict[str, str] = {}
    for prefix, name in _REPORTS.items():
        report = POC / "eval" / "reports" / f"{name}_100_QA_results_correct_books.md"
        for m in re.finditer(r"^\*\*(\d+)\. (.+?)\*\*\s*$", report.read_text(encoding="utf-8"), re.MULTILINE):
            text[f"{prefix}-{int(m[1]):03d}"] = m[2]
    pages: dict[str, set[tuple[str, int]]] = {}
    for case in load_claim_set(load_manifest("poc_claims_dev_v1")).cases:
        if case.question_id not in text:
            continue
        for source_id in case.claim.source_ids:
            if chunk := _CHUNK.fullmatch(source_id):
                book, page = _BOOKS.get(chunk[1], chunk[1]), int(chunk[2])
                pages.setdefault(case.question_id, set()).update({(book, page), (book, page + 1)})
    return [(text[i], found) for i, found in sorted(pages.items())]


GATE_V2 = local_root() / "evals" / "p2_gate_v2" / "questions.jsonl"
GATE_V2_SHA256 = "99314ea57ae0d00def18971fdcd1b8b1e1d7f67aff3f296274cafe1718bcb0e6"


def load_gate_questions(*, gate: bool = False) -> list[dict[str, Any]]:
    """The 30 new test questions (P2-D7), written from pages drawn at random by scripts/sample_gate.py.

    Kept outside git because their facts come from the books. Scored once, at the gate.
    """
    if not gate:
        raise HeldOutError("the new test questions are scored once, at the Phase 2 gate")
    data = GATE_V2.read_bytes()
    if hashlib.sha256(data).hexdigest() != GATE_V2_SHA256:
        raise DatasetError("the new test questions have changed")
    return [json.loads(line) for line in data.decode("utf-8").splitlines()]


def required_book_recall(required: list[str], found: list[str]) -> float:
    return len(set(required) & set(found)) / len(set(required))


P3_TEST = local_root() / "evals" / "p3_gate" / "questions.jsonl"
P3_TEST_SHA256 = "9d5bdc857ee179610809403685f6ecbd8f5f8cb65186f932eb8b7e23ded1311d"


def load_p3_test_questions(*, gate: bool = False, path: Path = P3_TEST) -> list[dict[str, Any]]:
    """The 30 Phase 3 test questions (P3-T03.2): 10 two-book, 10 one-book, 10 with no answer in the books.

    Pages drawn by `scripts/sample_gate.py --p3`, leaving out every page used before. Locked by hash before
    any model saw them; kept outside git. Scored once (P3-T08.1). None of their pages may be trained on.
    """
    if not gate:
        raise HeldOutError("the Phase 3 test questions are scored once, at P3-T08.1")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != P3_TEST_SHA256:
        raise DatasetError("the Phase 3 test questions have changed")
    return [json.loads(line) for line in data.decode("utf-8").splitlines()]
