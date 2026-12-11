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
_GRAPH = 0.25  # how much the graph's ranking counts beside the others (P2-D6)

_NEAREST = """
WITH best AS (
    SELECT input_md5, min(embedding <=> %(vector)s::vector) AS distance
    FROM passage_vector WHERE model = %(model)s GROUP BY input_md5
)
SELECT p.passage_id, p.source_id, p.section, p.body, p.page_start, p.page_end, p.showable,
       2 - b.distance - coalesce(c.distance, b.distance) AS score, p.chapter
FROM best b JOIN passage p USING (input_md5) LEFT JOIN best c ON c.input_md5 = md5(p.chapter)
WHERE p.showable AND p.searchable
ORDER BY score DESC, p.passage_id
LIMIT %(limit)s
"""


def nearest(conn: psycopg.Connection, vector: Vectors, *, limit: int = _DEPTH) -> list[Found]:
    """The passages that may be shown closest in meaning, with their chapter's. Every one is compared."""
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


def fuse(*rankings: list[Found], graph: list[Found] | None = None) -> list[Found]:
    """One list from several, by place in each (reciprocal rank fusion): their scores cannot be compared."""
    score: dict[str, float] = {}
    by_id: dict[str, Found] = {}
    for weight, ranking in [*((1.0, r) for r in rankings), (_GRAPH, graph or [])]:
        for place, f in enumerate(ranking, start=1):
            score[f.passage_id] = score.get(f.passage_id, 0.0) + weight / (_K + place)
            by_id.setdefault(f.passage_id, f)
    return [by_id[i] for i in sorted(score, key=lambda i: (-score[i], i))]


def for_species(found: list[Found], species: Species | None) -> list[Found]:
    """Without the passages that are about other animals only. One that names no animal is kept.

    One that names the asked animal and another is kept too: which of them a dose is for, the verifier checks.
    """
    if species is None:
        return found
    named = [
        {m.species for m in species_mentions(_key(f"{f.chapter or ''}. {f.section or ''}. {f.body}"))}
        for f in found
    ]
    return [f for f, animals in zip(found, named, strict=True) if not animals or species.value in animals]


def _key(text: str) -> str:
    return match_key(normalise(text).text)


def hybrid(
    conn: psycopg.Connection,
    question: str,
    vector: Vectors,
    *,
    species: Species | None = None,
    graph: list[Found] | None = None,
    limit: int = 6,
    per_book: int = 2,
) -> list[Found]:
    """The best passages that may be shown, by words and by meaning, at most `per_book` from one book."""
    by_words = search(conn, question, limit=_DEPTH, per_book=_DEPTH)
    found = for_species(fuse(by_words, nearest(conn, vector), graph=graph), species)
    return capped(found, limit=limit, per_book=per_book)
