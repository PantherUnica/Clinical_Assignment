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
NAMED_WINDOW = 20  # how far down a passage naming the asked animal may be moved up from (P3-D11, dev)

# Distances first, then the text of the best only: sorting the vectors or the text itself goes to disk.
_NEAREST = """
WITH apart AS MATERIALIZED (
    SELECT input_md5::text AS key, embedding <=> %(vector)s::vector AS distance
    FROM passage_vector WHERE model = %(model)s
),
best AS MATERIALIZED (SELECT key, min(distance) AS distance FROM apart GROUP BY key),
placed AS (
    SELECT p.passage_id, 2 - b.distance - coalesce(c.distance, b.distance) AS score
    FROM passage p JOIN best b ON b.key = p.input_md5::text LEFT JOIN best c ON c.key = md5(p.chapter)
    WHERE p.showable AND p.searchable
    ORDER BY score DESC, p.passage_id
    LIMIT %(limit)s
)
SELECT p.passage_id, p.source_id, p.section, p.body, p.page_start, p.page_end, p.showable,
       placed.score, concat_ws(' | ', p.chapter, p.above)
FROM placed JOIN passage p USING (passage_id)
ORDER BY placed.score DESC, p.passage_id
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
    The passage's own heading and text decide; its chapter only when they name no animal, so that a chapter
    never keeps a passage its own text rules out.
    """
    if species is None:
        return found

    def animals(text: str) -> set[str]:
        return {m.species for m in species_mentions(_key(text))}

    named = [animals(f"{f.section or ''}. {f.body}") or animals(f.chapter or "") for f in found]
    return [f for f, animals in zip(found, named, strict=True) if not animals or species.value in animals]


def named_first(found: list[Found], species: Species | None, *, window: int = NAMED_WINDOW) -> list[Found]:
    """The first `window` passages, those naming the asked animal in their own heading or text first.

    The verifier binds a claim to an animal only where the source names it (P3-D11), so these are the
    passages a claim can come from. The order is otherwise kept, and nothing is dropped or added.
    """
    if species is None:
        return found
    top = found[:window]
    named = [f for f in top if species.value in _animals(f"{f.section or ''}. {f.body}")]
    return named + [f for f in top if f not in named] + found[window:]


def _animals(text: str) -> set[str]:
    return {m.species for m in species_mentions(_key(text))}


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
    found = named_first(for_species(fuse(by_words, nearest(conn, vector), graph=graph), species), species)
    return capped(found, limit=limit, per_book=per_book)
