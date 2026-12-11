"""Build passages from the pages read by extract_pages.py and load them (P2-T02.2 to P2-T02.4).

    python scripts/load_corpus.py [book_id ...]

Prints counts, never book text. Every passage is first checked against the pages it names.
"""

from __future__ import annotations

import json
import sys
from collections import Counter

from vetai.config import Database, DbRole, get_admin_settings, local_root
from vetai.db import connect
from vetai.knowledge.corpus import REGISTER, BookFile, read_rows
from vetai.knowledge.passages import Built, body_size, build, opens_to_its_page, read_lines
from vetai.knowledge.store import load_book

PAGES = local_root() / "corpus" / "pages"


def main() -> int:
    wanted = set(sys.argv[1:])
    books = [BookFile(**b) for b in json.loads(REGISTER.read_text(encoding="utf-8"))]
    reasons: Counter[str] = Counter()
    print("| Book | Passages | May be shown | Not found on their page |")
    print("|---|---:|---:|---:|")
    with connect(get_admin_settings(), Database.KNOWLEDGE, DbRole.MIGRATOR) as conn:
        for book in books:
            path = PAGES / f"{book.book_id}.jsonl"
            if not path.exists() or (wanted and book.book_id not in wanted):
                continue
            pages = [p for p in read_rows(path) if p["content"]]
            lines = [x for p in pages for x in read_lines(p)]
            by_page: dict[int, str] = {}
            for x in lines:
                by_page[x.page] = by_page.get(x.page, "") + " " + x.text
            made: list[Built] = list(build(book.book_id, lines, body_size(lines)))
            lost = [p for p in made if not opens_to_its_page(p, by_page)]
            if lost:
                raise RuntimeError(f"{book.book_id}: {len(lost)} passages are not on the pages they name")
            load_book(conn, book, made)
            conn.commit()
            shown = sum(p.showable for p in made)
            reasons.update(r for p in made for r in p.reasons)
            print(
                f"| {book.book_id} | {len(made):,} | {shown:,} ({100 * shown / len(made):.0f}%) | 0 |",
                flush=True,
            )
    print("\nWhy passages may not be shown (a passage can have several reasons):")
    for reason, n in reasons.most_common():
        print(f"- {reason}: {n:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
