"""Give each passage the chapter it is in (P2-T04.3). Prints counts, never book text.

    python scripts/add_chapters.py

Run it after load_corpus.py, and then embed_corpus.py and build_graph.py.
"""

from __future__ import annotations

import json

import pymupdf  # type: ignore[import-untyped, unused-ignore]

from vetai.config import Database, DbRole, get_admin_settings, local_root
from vetai.db import connect
from vetai.knowledge.chapters import chapters
from vetai.knowledge.corpus import POC, REGISTER, read_rows


def main() -> int:
    pymupdf.TOOLS.mupdf_display_errors(False)  # type: ignore[no-untyped-call]
    with connect(get_admin_settings(), Database.KNOWLEDGE, DbRole.MIGRATOR) as conn:
        for book in json.loads(REGISTER.read_text(encoding="utf-8")):
            pages = local_root() / "corpus" / "pages" / f"{book['book_id']}.jsonl"
            if not pages.exists():
                continue
            with pymupdf.open(POC / "books" / book["file"]) as doc:  # type: ignore[no-untyped-call]
                found = chapters(doc.get_toc(), read_rows(pages))
            row = conn.execute(
                "WITH c AS (SELECT * FROM unnest(%s::int[], %s::text[]) AS c (page, chapter)), done AS ("
                " UPDATE passage p SET chapter = c.chapter FROM c"
                " WHERE p.source_id = %s AND p.page_start = c.page RETURNING 1) SELECT count(*) FROM done",
                (list(found), list(found.values()), book["book_id"]),
            ).fetchone()
            print(f"{book['book_id']:<32}{row[0] if row else 0:>7,} passages", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
