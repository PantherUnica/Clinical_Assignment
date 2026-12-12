"""Draw the pages for the new Phase 2 test questions (P2-D7), at random, before any search is run on them.

    python scripts/sample_gate.py

Writes %LOCALAPPDATA%/vetai/evals/p2_gate_v2/sample.json: book IDs and pages only. The rule and the seed are
fixed here so the draw can be repeated. Two-book topics are headings that two books both have in their
bookmarks: the search plays no part in choosing them.
"""

from __future__ import annotations

import json
import random
import re
from collections import Counter

import pymupdf  # type: ignore[import-untyped, unused-ignore]

from vetai.config import Database, DbRole, get_settings, local_root
from vetai.db import connect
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


def norm(title: str) -> str:
    return " ".join(re.sub(r"[^a-z ]", " ", title.lower()).split())


def main() -> int:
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
    rng = random.Random(SEED)  # noqa: S311 - a draw that must repeat, not a secret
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
        if pairs[pair] >= 2 or not all(
            sum(text_on.get((b, p + k), 0) for k in range(3)) >= 400 for b, p in chosen
        ):
            continue
        pairs[pair] += 1
        two.append({"topic": title, "pages": [{"book_id": b, "pdf_page": p} for b, p in chosen]})
        if len(two) == 15:
            break
    one: list[dict[str, object]] = []
    taken: set[tuple[str, int]] = set()
    rng = random.Random(SEED + 1)  # noqa: S311 - its own draw, so that a change above does not move it
    while len(one) < 15:
        book_id = rng.choice(sorted(b["book_id"] for b in books))
        page = rng.choice(sorted(p for (b, p), n in text_on.items() if b == book_id and n >= 600))
        if (book_id, page) not in taken:
            taken.add((book_id, page))
            one.append({"pages": [{"book_id": book_id, "pdf_page": page}]})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"seed": SEED, "two_book": two, "one_book": one}, indent=1), encoding="utf-8")
    for row in two + one:
        print(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
