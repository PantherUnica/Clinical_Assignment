"""Full-text search over the book passages (P2-T04.2)."""

from __future__ import annotations

from dataclasses import dataclass

import psycopg

# Postgres ranks by how often a word is in a passage, but not by how rare the word is, so "dog" would count
# as much as "fomepizole". Each word of the question is therefore weighted by its rarity.
_SEARCH = """
WITH total AS (SELECT count(*)::float AS n FROM passage WHERE searchable),
term AS (
    SELECT quote_literal(lexeme)::tsquery AS q FROM unnest(to_tsvector('english', %(question)s))
),
weighted AS (
    SELECT term.q, ln(1 + (SELECT n FROM total) / (1 + count(p.passage_id))) AS rarity
    FROM term LEFT JOIN passage p ON p.words @@ term.q AND p.searchable
    GROUP BY term.q
),
scored AS (
    SELECT p.passage_id, sum(w.rarity * ts_rank('{0.1, 0.1, 0.1, 0.2}', p.words, w.q, 1)) AS score
    FROM weighted w JOIN passage p ON p.words @@ w.q AND p.searchable
    WHERE p.showable OR NOT %(showable_only)s
    GROUP BY p.passage_id
),
placed AS (
    SELECT s.passage_id, s.score, row_number() OVER (
        PARTITION BY p.source_id ORDER BY s.score DESC, s.passage_id
    ) AS place
    FROM scored s JOIN passage p USING (passage_id)
)
SELECT p.passage_id, p.source_id, p.section, p.body, p.page_start, p.page_end, p.showable,
       placed.score, concat_ws(' | ', p.chapter, p.above)
FROM placed JOIN passage p USING (passage_id)
WHERE placed.place <= %(per_book)s
ORDER BY placed.score DESC, p.passage_id
LIMIT %(limit)s
"""


@dataclass(frozen=True)
class Found:
    passage_id: str
    source_id: str
    section: str | None
    body: str
    page_start: int
    page_end: int
    showable: bool
    score: float
    chapter: str | None = None  # and larger headings: for ruling out other species. Never shown


def search(
    conn: psycopg.Connection, question: str, *, limit: int = 6, per_book: int = 2, showable_only: bool = True
) -> list[Found]:
    """The best passages for a question, at most `per_book` from one book."""
    rows = conn.execute(
        _SEARCH,
        {
            "question": question.replace("\x00", " "),
            "limit": limit,
            "per_book": per_book,
            "showable_only": showable_only,
        },
    ).fetchall()
    return [Found(*row) for row in rows]
