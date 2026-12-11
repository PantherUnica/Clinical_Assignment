"""Make the search model's vectors for every passage that may be shown, and its chapter (P2-T03.3).

    python scripts/embed_corpus.py

It can be stopped and started again: it only does what is missing.
"""

from __future__ import annotations

import time

from vetai.config import Database, DbRole, get_admin_settings
from vetai.db import connect
from vetai.models.embedding import VERSION, Embedder, literal

BATCH = 16

_MISSING = """
(SELECT DISTINCT ON (p.input_md5) p.input_md5, coalesce(p.section || E'\\n', '') || p.body
FROM passage p
WHERE p.showable AND p.searchable
  AND NOT EXISTS (SELECT 1 FROM passage_vector v WHERE v.input_md5 = p.input_md5 AND v.model = %(model)s))
UNION SELECT md5(p.chapter), p.chapter
FROM passage p
WHERE p.showable AND p.searchable AND p.chapter IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM passage_vector v WHERE v.input_md5 = md5(p.chapter) AND v.model = %(model)s)
"""


def main() -> int:
    embedder = Embedder()
    with connect(get_admin_settings(), Database.KNOWLEDGE, DbRole.MIGRATOR) as conn:
        todo = conn.execute(_MISSING, {"model": VERSION}).fetchall()
        conn.commit()
        print(f"{len(todo):,} passages to do", flush=True)
        todo.sort(key=lambda row: len(row[1]))  # passages of one length together, so no time goes on padding
        started = time.perf_counter()
        for at in range(0, len(todo), BATCH):
            batch = [(key, embedder.encode(text).parts) for key, text in todo[at : at + BATCH]]
            flat = [(key, n, part) for key, parts in batch for n, part in enumerate(parts)]
            groups = [flat[i : i + BATCH] for i in range(0, len(flat), BATCH)]
            vectors = [v for group in groups for v in embedder.run([part for _, _, part in group])]
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO passage_vector (input_md5, model, part, embedding) VALUES (%s, %s, %s, %s)",
                    [(key, VERSION, n, literal(v)) for (key, n, _), v in zip(flat, vectors, strict=True)],
                )
            conn.commit()  # all parts of a passage together, so a stopped run leaves none half done
            done = at + len(batch)
            if done % (BATCH * 100) == 0 or done == len(todo):
                minutes = (time.perf_counter() - started) / 60
                print(f"{done:,} of {len(todo):,}, {minutes:.1f} minutes", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
