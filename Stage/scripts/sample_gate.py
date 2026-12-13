"""Draw the pages for the new Phase 2 test questions (P2-D7), at random, before any search is run on them.

    python scripts/sample_gate.py         # Phase 2 (P2-D7)
    python scripts/sample_gate.py --p3    # Phase 3 (P3-T03.2): a new seed, and no page used before

Writes %LOCALAPPDATA%/vetai/evals/p2_gate_v2/sample.json (or p3_gate/): book IDs and pages only. The rule
and the seed are fixed here so the draw can be repeated. Two-book topics are headings that two books both
have in their bookmarks: the search plays no part in choosing them.
"""

from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf  # type: ignore[import-untyped, unused-ignore]

from vetai.config import Database, DbRole, get_settings, local_root
from vetai.db import connect
from vetai.evaluation.datasets import load_claim_set, load_manifest
from vetai.knowledge.corpus import POC, REGISTER

SEED = 20261212
LEFT_OUT = {"saunders-vet-dictionary", "vaccination-schedule", "differential-diagnosis-lists"}
GENERIC = re.compile(
    r"\b(introduction|summary|references?|index|contents|appendix|chapter|section|part|overview|general"
    r"|preface|glossary|bibliography|suggested|reading|review|questions|case|key points?|objectives"
    # added after the first draw, which gave such titles: too general to ask about (P2-D7)
    r"|history|anatomy|physiology|client|education|antibiotics?|foreword|features|clinical|presentation|trauma)\b"
)
OUT = local_root() / "evals" / "p2_gate_v2" / "sample.json"
P3_SEED = 20261213
P3_OUT = local_root() / "evals" / "p3_gate" / "sample.json"
NEAR = 2  # pages either side of a used page that are left out too
_CHUNK = re.compile(r"(.+)_p(\d+)_\d+")
_BOOKS = {  # the PoC's first names for two books
    "bsava-formulations-document": "bsava-formulary",
    "blackwell-s-five-minute-veterinary-consult-canine-and-feline": "blackwell-5min-canine-feline",
}


def norm(title: str) -> str:
    return " ".join(re.sub(r"[^a-z ]", " ", title.lower()).split())


def used_pages() -> set[tuple[str, int]]:
    """Every page a test or development set has used, with NEAR pages either side."""
    evals = local_root() / "evals"
    pages: set[tuple[str, int]] = set()
    sample = json.loads((evals / "p2_gate_v2" / "sample.json").read_text(encoding="utf-8"))
    for row in sample["two_book"] + sample["one_book"]:
        pages |= {(p["book_id"], p["pdf_page"]) for p in row["pages"]}
    for line in (evals / "p2_gate_v2" / "questions.jsonl").read_text(encoding="utf-8").splitlines():
        pages |= {(f["book_id"], f["pdf_page"]) for f in json.loads(line)["key_facts"]}
    for line in (evals / "p3_dev" / "passages.jsonl").read_text(encoding="utf-8").splitlines():
        for found in json.loads(line)["passages"]:
            pages |= {(found["book_id"], n) for n in range(found["page_start"], found["page_end"] + 1)}
    for name in ("poc_claims_dev_v1", "poc_claims_held_out_v1"):  # page IDs only, nothing is scored
        for case in load_claim_set(load_manifest(name), gate=True).cases:
            for source_id in case.claim.source_ids:
                if chunk := _CHUNK.fullmatch(source_id):
                    pages.add((_BOOKS.get(chunk[1], chunk[1]), int(chunk[2])))
    return {(b, p + k) for b, p in pages for k in range(-NEAR, NEAR + 1)}


def main(seed: int = SEED, out: Path = OUT, used: set[tuple[str, int]] | None = None, each: int = 15) -> int:
    used = used or set()
    pymupdf.TOOLS.mupdf_display_errors(False)  # type: ignore[no-untyped-call]
    books = [b for b in json.loads(REGISTER.read_text(encoding="utf-8")) if not b["skipped"]]
    books = [b for b in books if b["book_id"] not in LEFT_OUT]
    where: dict[str, dict[str, int]] = {}  # title: book: first page
    for book in books:
        with pymupdf.open(POC / "books" / book["file"]) as doc:  # type: ignore[no-untyped-call]
            for _, title, page in doc.get_toc():
                key = norm(title)
                if 4 < len(key) < 50 and page > 0:
                    where.setdefault(key, {}).setdefault(book["book_id"], page)
    with connect(get_settings(), Database.KNOWLEDGE, DbRole.APP) as conn:
        conn.execute("SET statement_timeout = 0")  # one long count, not a vet's question
        rows = conn.execute(
            "SELECT source_id, page_start, sum(length(body)) FROM passage WHERE showable AND searchable"
            " GROUP BY 1, 2"
        ).fetchall()
    text_on = {(b, p): n for b, p, n in rows}
    rng = random.Random(seed)  # noqa: S311 - a draw that must repeat, not a secret
    shared = sorted(t for t, bs in where.items() if len(bs) >= 2)
    rng.shuffle(shared)
    two: list[dict[str, object]] = []
    pairs: Counter[tuple[str, ...]] = Counter()
    for title in shared:
        if GENERIC.search(title):  # skipped here, not before the shuffle, so that the order never changes
            continue
        chosen = sorted(where[title].items())[:2]
        pair = tuple(b for b, _ in chosen)
        # some text that may be shown on the heading's page or the next two, in both books
        if any((b, p + k) in used for b, p in chosen for k in range(3)):
            continue
        if pairs[pair] >= 2 or not all(
            sum(text_on.get((b, p + k), 0) for k in range(3)) >= 400 for b, p in chosen
        ):
            continue
        pairs[pair] += 1
        two.append({"topic": title, "pages": [{"book_id": b, "pdf_page": p} for b, p in chosen]})
        if len(two) == each:
            break
    one: list[dict[str, object]] = []
    taken: set[tuple[str, int]] = set()
    rng = random.Random(seed + 1)  # noqa: S311 - its own draw, so that a change above does not move it
    while len(one) < each:
        book_id = rng.choice(sorted(b["book_id"] for b in books))
        page = rng.choice(sorted(p for (b, p), n in text_on.items() if b == book_id and n >= 600))
        if (book_id, page) not in taken and (book_id, page) not in used:
            taken.add((book_id, page))
            one.append({"pages": [{"book_id": book_id, "pdf_page": page}]})
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"seed": seed, "two_book": two, "one_book": one}, indent=1), encoding="utf-8")
    for row in two + one:
        print(row)
    return 0


if __name__ == "__main__":
    # 10 two-book and 10 one-book pages; the 10 no-answer questions need no page (P3-D5)
    raise SystemExit(main(P3_SEED, P3_OUT, used_pages(), 10) if "--p3" in sys.argv[1:] else main())
