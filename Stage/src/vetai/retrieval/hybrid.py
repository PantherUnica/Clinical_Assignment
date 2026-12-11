"""Search by words and by meaning together (P2-T04.3)."""

from __future__ import annotations

from collections import Counter

import psycopg

from vetai.contracts import Species
from vetai.models.embedding import VERSION, Vectors, literal
from vetai.retrieval.fulltext import Found, search
from vetai.text import match_key, normalise
from vetai.text.clinical import species_mentions

_DEPTH = 100  # how many passages of each search are joined
_K = 60  # the usual constant of reciprocal rank fusion

_NEAREST = """
WITH best AS (
    SELECT input_md5, min(embedding <=> %(vector)s::vector) AS distance
    FROM passage_vector WHERE model = %(model)s GROUP BY input_md5
)
SELECT p.passage_id, p.source_id, p.section, p.body, p.page_start, p.page_end, p.showable, 1 - b.distance
FROM best b JOIN passage p USING (input_md5)
WHERE p.showable AND p.searchable
ORDER BY b.distance, p.passage_id
LIMIT %(limit)s
"""


def nearest(conn: psycopg.Connection, vector: Vectors, *, limit: int = _DEPTH) -> list[Found]:
    """The passages that may be shown whose meaning is closest. Every one is compared: none is skipped."""
    rows = conn.execute(_NEAREST, {"vector": literal(vector), "model": VERSION, "limit": limit}).fetchall()
    return [Found(*row) for row in rows]


def capped(found: list[Found], *, limit: int = 6, per_book: int = 2) -> list[Found]:
    books: Counter[str] = Counter()
    out = []
    for f in found:
        books[f.source_id] += 1
        if books[f.source_id] <= per_book:
            out.append(f)
    return out[:limit]


def fuse(*rankings: list[Found]) -> list[Found]:
    """One list from several, by place in each (reciprocal rank fusion): their scores cannot be compared."""
    score: dict[str, float] = {}
    by_id: dict[str, Found] = {}
    for ranking in rankings:
        for place, f in enumerate(ranking, start=1):
            score[f.passage_id] = score.get(f.passage_id, 0.0) + 1 / (_K + place)
            by_id.setdefault(f.passage_id, f)
    return [by_id[i] for i in sorted(score, key=lambda i: (-score[i], i))]


def for_species(found: list[Found], species: Species | None) -> list[Found]:
    """Without the passages that are about other animals only. One that names no animal is kept."""
    if species is None:
        return found
    named = [{m.species for m in species_mentions(_key(f"{f.section or ''}. {f.body}"))} for f in found]
    return [f for f, animals in zip(found, named, strict=True) if not animals or species.value in animals]


def _key(text: str) -> str:
    return match_key(normalise(text).text)


def hybrid(
    conn: psycopg.Connection,
    question: str,
    vector: Vectors,
    *,
    species: Species | None = None,
    also: list[Found] | None = None,
    limit: int = 6,
    per_book: int = 2,
) -> list[Found]:
    """The best passages that may be shown, by words and by meaning, at most `per_book` from one book.

    `also` is a third ranking, the graph's.
    """
    by_words = search(conn, question, limit=_DEPTH, per_book=_DEPTH)
    found = for_species(fuse(by_words, nearest(conn, vector), also or []), species)
    return capped(found, limit=limit, per_book=per_book)
